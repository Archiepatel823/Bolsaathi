class PCMCapture extends AudioWorkletProcessor {
  constructor() { super(); this.samples = []; this.position = 0; this.pending = []; }
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (!channel) return true;
    this.samples.push(...channel);
    const ratio = sampleRate / 16000;
    while (this.position + 1 < this.samples.length) {
      const i = Math.floor(this.position), fraction = this.position - i;
      const sample = this.samples[i] * (1 - fraction) + this.samples[i + 1] * fraction;
      this.pending.push(Math.round(Math.max(-1, Math.min(1, sample)) * (sample < 0 ? 32768 : 32767)));
      this.position += ratio;
      if (this.pending.length === 2048) {
        const buffer = new ArrayBuffer(4096), view = new DataView(buffer);
        this.pending.forEach((v, n) => view.setInt16(n * 2, v, true));
        this.port.postMessage(buffer, [buffer]); this.pending = [];
      }
    }
    const consumed = Math.floor(this.position);
    this.samples.splice(0, consumed); this.position -= consumed;
    return true;
  }
}
registerProcessor('pcm-capture', PCMCapture);
