const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("veronaDesktop", {
  agentEnabled: process.argv.includes("--verona-agent"),
  agentReady: () => ipcRenderer.invoke("verona:agent-ready"),
  agentResult: (value) => ipcRenderer.invoke("verona:agent-result", value),
  agentAppearance: (value) => ipcRenderer.invoke("verona:agent-appearance", value),
  agentControls: (value) => ipcRenderer.invoke("verona:agent-controls", value),
  speechDucking: active => ipcRenderer.invoke("verona:speech-ducking", active),
  onWindowWarning: callback => {
    const handler = (_event, message) => callback(message);
    ipcRenderer.on("verona:window-warning", handler);
    return () => ipcRenderer.removeListener("verona:window-warning", handler);
  },
  onSpeechDuckingError: callback => {
    const handler = (_event, message) => callback(message);
    ipcRenderer.on("verona:speech-ducking-error", handler);
    return () => ipcRenderer.removeListener("verona:speech-ducking-error", handler);
  },
  onAgent: (callback) => {
    const handler = (_event, value) => callback(value);
    ipcRenderer.on("verona:agent", handler);
    return () => ipcRenderer.removeListener("verona:agent", handler);
  },
  command: (action, value) => ipcRenderer.invoke("verona:command", action, value),
  headMenu: (state, anchor) => ipcRenderer.invoke("verona:menu-open", state, anchor),
  menuState: state => ipcRenderer.invoke("verona:menu-publish", state),
  menuResult: result => ipcRenderer.invoke("verona:menu-result", result),
  onMenuAction: callback => ipcRenderer.on("verona:menu-action", (_event, value) => callback(value)),
  onCursor: (callback) => {
    const handler = (_event, position) => callback(position);
    ipcRenderer.on("verona:cursor", handler);
    return () => ipcRenderer.removeListener("verona:cursor", handler);
  },
  onMode: (callback) => {
    const handler = (_event, state) => callback(state);
    ipcRenderer.on("verona:mode", handler);
    return () => ipcRenderer.removeListener("verona:mode", handler);
  },
});
