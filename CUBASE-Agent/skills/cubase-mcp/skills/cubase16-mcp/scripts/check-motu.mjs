// Cubase MCP's fixed-header capture format only. No playback or device access.
export function checkMotu(b, minimumSeconds = 0) {
  if (!Number.isFinite(minimumSeconds) || minimumSeconds < 0) throw RangeError('Invalid duration')
  if (!Buffer.isBuffer(b) || b.length <= 44 || (b.length - 44) % 4 ||
      b.toString('ascii', 0, 4) !== 'RIFF' || b.readUInt32LE(4) !== b.length - 8 ||
      b.toString('ascii', 8, 16) !== 'WAVEfmt ' || b.readUInt32LE(16) !== 16 ||
      b.readUInt16LE(20) !== 1 || b.readUInt16LE(22) !== 2 ||
      b.readUInt32LE(24) !== 48000 || b.readUInt32LE(28) !== 192000 ||
      b.readUInt16LE(32) !== 4 || b.readUInt16LE(34) !== 16 ||
      b.toString('ascii', 36, 40) !== 'data' || b.readUInt32LE(40) !== b.length - 44) {
    throw Error('Expected a complete MCP stereo PCM16 48 kHz WAV')
  }
  const seconds = (b.length - 44) / 192000
  if (seconds < minimumSeconds) throw Error('Capture too short')
  const peaks = []
  for (let pos = 44; pos < b.length;) {
    const end = Math.min(pos + 192000, b.length)
    let left = 0, right = 0
    for (; pos < end; pos += 4) {
      left = Math.max(left, Math.abs(b.readInt16LE(pos)))
      right = Math.max(right, Math.abs(b.readInt16LE(pos + 2)))
    }
    peaks.push([left, right])
  }
  if (!peaks.some(([l, r]) => l || r)) throw Error('Capture is silent')
  return { seconds, peaks }
}
