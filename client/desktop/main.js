// Windows desktop window: loads the same app that runs on the phone (built into ../dist)
const { app, BrowserWindow, Menu, net, protocol } = require('electron');
const path = require('path');
const { pathToFileURL } = require('url');

const DIST = path.join(__dirname, '..', 'dist');
protocol.registerSchemesAsPrivileged([{ scheme: 'app', privileges: { standard: true, supportFetchAPI: true } }]);

app.whenReady().then(() => {
  protocol.handle('app', request => {
    const name = decodeURIComponent(new URL(request.url).pathname);
    let file = path.join(DIST, name === '/' ? 'index.html' : name);
    if (!file.startsWith(DIST + path.sep)) file = path.join(DIST, 'index.html');
    return net.fetch(pathToFileURL(file).toString());
  });
  Menu.setApplicationMenu(null);
  const win = new BrowserWindow({ width: 1200, height: 800, title: 'Hakeem' });
  win.loadURL('app://hakeem/');
});

app.on('window-all-closed', () => app.quit());
