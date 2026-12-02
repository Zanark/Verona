const {contextBridge, ipcRenderer} = require("electron");

contextBridge.exposeInMainWorld("veronaMenu", {
  read: () => ipcRenderer.invoke("verona:menu-read"),
  action: (id, value) => ipcRenderer.invoke("verona:menu-action", id, value),
  dismiss: () => ipcRenderer.invoke("verona:menu-dismiss"),
  onState: callback => ipcRenderer.on("verona:menu-state", (_event, state) => callback(state)),
});
