export class AudioSession {
  private static readonly maxQueuedSeconds = 90;
  private static readonly playbackRate = 1.08;
  context = new AudioContext({sampleRate: 16000});
  stream?: MediaStream;
  capture?: AudioWorkletNode;
  source?: MediaStreamAudioSourceNode;
  playing = new Set<AudioBufferSourceNode>();
  next = 0;
  onIdle?: () => void;
  async start(onPCM: (buffer: ArrayBuffer) => void) {
    await this.context.resume();
    this.stream = await navigator.mediaDevices.getUserMedia({audio:{channelCount:1, echoCancellation:true, noiseSuppression:true, autoGainControl:true}});
    if (this.context.state === 'closed') { this.stream.getTracks().forEach(t=>t.stop()); return; }
    await this.context.audioWorklet.addModule('/pcm-worklet.js');
    this.source = this.context.createMediaStreamSource(this.stream);
    this.capture = new AudioWorkletNode(this.context, 'pcm-capture');
    this.capture.port.onmessage = event => onPCM(event.data);
    this.source.connect(this.capture);
    const mute = this.context.createGain(); mute.gain.value = 0;
    this.capture.connect(mute).connect(this.context.destination);
  }
  play(base64: string) {
    const bytes = Uint8Array.from(atob(base64), c => c.charCodeAt(0));
    const pcm = new DataView(bytes.buffer);
    const buffer = this.context.createBuffer(1, bytes.length / 2, 24000);
    const channel = buffer.getChannelData(0);
    for (let i = 0; i < channel.length; i++) channel[i] = pcm.getInt16(i * 2, true) / 32768;
    const node = this.context.createBufferSource(); node.buffer = buffer; node.connect(this.context.destination);
    node.playbackRate.value = AudioSession.playbackRate;
    this.next = Math.max(this.next, this.context.currentTime);
    if (this.next - this.context.currentTime > AudioSession.maxQueuedSeconds) throw new Error('Audio playback is too far behind. Please interrupt and try again.');
    node.start(this.next); this.next += buffer.duration / AudioSession.playbackRate; this.playing.add(node);
    node.onended = () => { this.playing.delete(node); if (!this.playing.size) this.onIdle?.(); };
  }
  interrupt() { this.playing.forEach(node => { node.onended = null; node.stop(); }); this.playing.clear(); this.next = 0; }
  close() { this.interrupt(); this.stream?.getTracks().forEach(t=>t.stop()); this.capture?.disconnect(); this.source?.disconnect(); if(this.context.state !== 'closed') void this.context.close(); }
}
