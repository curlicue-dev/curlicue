// Wakes up when the PC is done. The message is empty, so the words are here. Nothing is kept or changed on the way to the page.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
self.addEventListener("push", (event) => event.waitUntil(self.registration.showNotification("Curlicue", { body: "Your PC is done. Open to see it.", icon: "/icon-180.png", tag: "done", renotify: true })));
self.addEventListener("notificationclick", (event) => { event.notification.close(); event.waitUntil((async () => { const [open] = await self.clients.matchAll({ type: "window" }); return open ? open.focus() : self.clients.openWindow("/"); })()); });
