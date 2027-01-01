// Hands on what the microphone hears in small pieces. It runs beside the window, so it goes on when another program lies over it.
registerProcessor("ear", class extends AudioWorkletProcessor {
  constructor() { super(); this.box = new Float32Array(512); this.at = 0; }
  process([[sound]]) {
    for (const v of sound || []) { this.box[this.at++] = v; if (this.at === 512) { this.port.postMessage(this.box.slice()); this.at = 0; } }
    return true;
  }
});
