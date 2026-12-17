const fs = require('fs');
const http = require('http');
const mqtt = require('mqtt');
const WebSocket = require('ws');

const options = JSON.parse(fs.readFileSync('/data/options.json', 'utf8'));
const PIXELIX_IP = options.pixelix_ip;
const MQTT_BROKER = `mqtt://${options.mqtt_host}:${options.mqtt_port}`;
const MQTT_PASSWORD = options.mqtt_password || 'CHANGE_ME_ON_DEPLOY';
const PIXELIX_AUTH = Buffer.from('lu45:trepske908').toString('base64');
const CONFIG_PATH = '/data/pixelix.json';

let config = {
  scheduleEnabled: false,
  offTime: '23:00',
  onTime: '05:40',
  state: 'on',
  brightness: 40
};
try {
  if (fs.existsSync(CONFIG_PATH)) config = { ...config, ...JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf8')) };
} catch (err) { console.error('[config] load failed:', err.message); }

let mqttClient;
let notificationTimer;

function saveConfig() {
  try { fs.writeFileSync(CONFIG_PATH, JSON.stringify(config, null, 2)); }
  catch (err) { console.error('[config] save failed:', err.message); }
  publishState();
}

function publishState() {
  if (!mqttClient?.connected) return;
  mqttClient.publish('pixelix/light/state', JSON.stringify({
    state: config.state === 'on' ? 'ON' : 'OFF',
    brightness: config.brightness || 10
  }), { retain: true });
  mqttClient.publish('pixelix/schedule/state', config.scheduleEnabled ? 'ON' : 'OFF', { retain: true });
  const hours = `${config.offTime || '23:00'} - ${config.onTime || '06:00'}`;
  mqttClient.publish('pixelix/schedule/hours', hours, { retain: true });
  mqttClient.publish('pixelix/schedule/attributes', JSON.stringify({
    off_time: config.offTime, on_time: config.onTime, hours
  }), { retain: true });
}

function callPixelix(path, method = 'GET') {
  return new Promise(resolve => {
    const req = http.request({
      hostname: PIXELIX_IP, port: 80, path, method,
      headers: { Authorization: `Basic ${PIXELIX_AUTH}` }, timeout: 3000
    }, res => {
      let body = '';
      res.on('data', chunk => body += chunk);
      res.on('end', () => { try { resolve(JSON.parse(body)); } catch { resolve({ raw: body }); } });
    });
    req.on('error', err => resolve({ error: err.message }));
    req.on('timeout', () => { req.destroy(); resolve({ error: 'timeout' }); });
    req.end();
  });
}

function sendWsCommand(command) {
  return new Promise(resolve => {
    const ws = new WebSocket(`ws://${PIXELIX_IP}/ws`, { headers: { Authorization: `Basic ${PIXELIX_AUTH}` } });
    let response = '';
    const timer = setTimeout(() => { try { ws.close(); } catch {} resolve(response); }, 2500);
    ws.on('open', () => ws.send(command));
    ws.on('message', msg => {
      response += msg.toString() + '\n';
      if (response.includes('ACK') || response.includes('NACK')) {
        clearTimeout(timer); try { ws.close(); } catch {} resolve(response);
      }
    });
    ws.on('error', () => { clearTimeout(timer); resolve(response); });
  });
}

async function toggleDisplay() { return callPixelix('/rest/api/v1/button?actionId=5', 'POST'); }

async function setDisplay(state) {
  state = state === 'on' ? 'on' : 'off';
  if (config.state !== state) { await toggleDisplay(); config.state = state; saveConfig(); }
  return { state: config.state };
}

async function setBrightness(value) {
  const percent = Math.max(10, Math.min(100, parseInt(value, 10) || 10));
  const raw = Math.max(25, Math.min(255, Math.round(percent * 2.55)));
  const response = await sendWsCommand(`BRIGHTNESS;${raw}`);
  if (!response.includes('NACK')) console.log(`[Pixelix] brightness ${percent}% (raw ${raw})`);
  await callPixelix(`/rest/api/v1/setting?key=brightness&value=${percent}`, 'POST');
  config.brightness = percent;
  saveConfig();
  return { brightness: percent, raw };
}

async function findNotificationSlot() {
  const res = await callPixelix('/rest/api/v1/display/slots');
  if (res?.data?.slots) {
    const index = res.data.slots.findIndex(slot => slot.name === 'JustTextPlugin');
    if (index >= 0) return { slotId: index, uid: res.data.slots[index].uid };
  }
  const installed = await callPixelix('/rest/api/v1/plugin/install?name=JustTextPlugin', 'POST');
  if (installed?.data) return { slotId: installed.data.slotId, uid: installed.data.uid };
  return { slotId: 4, uid: 21262 };
}

async function jumpToSlot(slotId) {
  for (let i = 0; i < 8; i++) {
    const current = await sendWsCommand('GETDISP');
    const match = current.match(/ACK;(\d+);/);
    if (match && Number(match[1]) === slotId) return true;
    await sendWsCommand('BUTTON;1');
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  return false;
}

async function clearNotification() {
  if (notificationTimer) clearTimeout(notificationTimer);
  const { slotId, uid } = await findNotificationSlot();
  await callPixelix(`/rest/api/v1/display/uid/${uid}/text?text=%20`, 'POST');
  await sendWsCommand('BUTTON;1');
  mqttClient.publish('pixelix/notify/text', 'Brak aktywnego komunikatu', { retain: true });
  return { status: 'cleared', slotId, uid };
}

async function sendNotification(text, duration = 10) {
  if (!text) return { status: 'empty' };
  const { slotId, uid } = await findNotificationSlot();
  await callPixelix(`/rest/api/v1/display/uid/${uid}/text?text=${encodeURIComponent(text)}`, 'POST');
  await jumpToSlot(slotId);
  mqttClient.publish('pixelix/notify/text', text, { retain: true });
  mqttClient.publish('pixelix/notify/attributes', JSON.stringify({ last_message: text, timestamp: new Date().toISOString(), duration }), { retain: true });
  if (notificationTimer) clearTimeout(notificationTimer);
  notificationTimer = setTimeout(() => clearNotification().catch(err => console.error('[notify]', err.message)), Math.max(3000, Math.min(60000, duration * 1000)));
  return { status: 'ok', text, duration };
}

function discovery() {
  const device = { identifiers: ['pixelix_display'], name: 'Pixelix', model: 'Pixelix LED Matrix', manufacturer: 'Pixelix', configuration_url: `http://${PIXELIX_IP}` };
  const common = { availability_topic: 'pixelix/status', payload_available: 'online', payload_not_available: 'offline', device };
  mqttClient.publish('homeassistant/light/pixelix/config', JSON.stringify({ ...common, name: null, object_id: 'pixelix', unique_id: 'pixelix_display_main', schema: 'json', state_topic: 'pixelix/light/state', command_topic: 'pixelix/light/set', brightness: true, brightness_scale: 100 }), { retain: true });
  mqttClient.publish('homeassistant/switch/pixelix_harmonogram/config', JSON.stringify({ ...common, name: 'Harmonogram nocny', object_id: 'pixelix_harmonogram', unique_id: 'pixelix_display_schedule', state_topic: 'pixelix/schedule/state', command_topic: 'pixelix/schedule/set', payload_on: 'ON', payload_off: 'OFF', state_on: 'ON', state_off: 'OFF', json_attributes_topic: 'pixelix/schedule/attributes' }), { retain: true });
  mqttClient.publish('homeassistant/sensor/pixelix_godziny_nocne/config', JSON.stringify({ ...common, name: 'Godziny nocne', object_id: 'pixelix_godziny_nocne', unique_id: 'pixelix_display_schedule_hours', state_topic: 'pixelix/schedule/hours', icon: 'mdi:clock-outline' }), { retain: true });
  mqttClient.publish('homeassistant/sensor/pixelix_ostatni_komunikat/config', JSON.stringify({ ...common, name: 'Ostatni komunikat', object_id: 'pixelix_ostatni_komunikat', unique_id: 'pixelix_display_last_message', state_topic: 'pixelix/notify/text', json_attributes_topic: 'pixelix/notify/attributes', icon: 'mdi:message-badge-outline' }), { retain: true });
  mqttClient.publish('homeassistant/button/pixelix_wyczysc_komunikat/config', JSON.stringify({ ...common, name: 'Wyczyść komunikat', object_id: 'pixelix_wyczysc_komunikat', unique_id: 'pixelix_display_clear_message', command_topic: 'pixelix/notify/clear', icon: 'mdi:message-minus-outline' }), { retain: true });
}

mqttClient = mqtt.connect(MQTT_BROKER, {
  username: options.mqtt_username, password: MQTT_PASSWORD,
  clientId: `pixelix_ha_${Math.random().toString(16).slice(2)}`,
  will: { topic: 'pixelix/status', payload: 'offline', retain: true, qos: 1 }
});
mqttClient.on('connect', () => {
  console.log(`[MQTT] connected to ${MQTT_BROKER}`);
  mqttClient.publish('pixelix/status', 'online', { retain: true });
  discovery();
  mqttClient.subscribe(['pixelix/light/set', 'pixelix/schedule/set', 'pixelix/notify/set', 'pixelix/notify/clear']);
  publishState();
});
mqttClient.on('error', err => console.error('[MQTT]', err.message));
mqttClient.on('message', async (topic, message) => {
  try {
    const raw = message.toString();
    if (topic === 'pixelix/light/set') {
      const data = JSON.parse(raw);
      if (data.state) await setDisplay(data.state.toLowerCase());
      if (typeof data.brightness === 'number') await setBrightness(data.brightness);
      publishState();
    } else if (topic === 'pixelix/schedule/set') {
      config.scheduleEnabled = raw.toUpperCase() === 'ON'; saveConfig();
    } else if (topic === 'pixelix/notify/set') {
      let text = raw, duration = 10;
      try { const data = JSON.parse(raw); if (data && typeof data === 'object') { text = data.text || ''; duration = parseInt(data.duration, 10) || 10; } } catch {}
      await sendNotification(text, duration);
    } else if (topic === 'pixelix/notify/clear') await clearNotification();
  } catch (err) { console.error('[MQTT] command failed:', err.message); }
});

let lastMinute = '';
setInterval(async () => {
  if (!config.scheduleEnabled) return;
  const now = new Date().toLocaleTimeString('pl-PL', { timeZone: 'Europe/Warsaw', hour: '2-digit', minute: '2-digit' });
  if (now === lastMinute) return;
  if (now === config.offTime && config.state !== 'off') { lastMinute = now; await setDisplay('off'); }
  if (now === config.onTime && config.state !== 'on') { lastMinute = now; await setDisplay('on'); }
}, 30000);
