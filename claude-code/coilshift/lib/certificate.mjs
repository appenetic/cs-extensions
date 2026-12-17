// A self-signed certificate from Node's own crypto, for Windows, which has no
// openssl of its own. The same kind ensureCertificate makes with openssl: ECDSA
// on P-256 with a named curve, SHA-256, valid for ten years.
import crypto from 'node:crypto'

const DAY = 24 * 3600 * 1000

// ---------------------------------------------------------------- DER

function der(tag, ...parts) {
  const body = Buffer.concat(parts)
  if (body.length < 128) return Buffer.concat([Buffer.from([tag, body.length]), body])
  const size = []
  for (let n = body.length; n > 0; n >>>= 8) size.unshift(n & 255)
  return Buffer.concat([Buffer.from([tag, 0x80 | size.length, ...size]), body])
}
const sequence = (...parts) => der(0x30, ...parts)
const oid = (hex) => der(0x06, Buffer.from(hex, 'hex'))
const TRUE = der(0x01, Buffer.from([255]))

const ECDSA_SHA256 = sequence(oid('2a8648ce3d040302'))
const COMMON_NAME = oid('550403')
const BASIC_CONSTRAINTS = oid('551d13')

// UTCTime, which X.509 prescribes for dates before 2050.
const time = (ms) => der(0x17, Buffer.from(new Date(ms).toISOString().replace(/[-:T]|\.\d+/g, '').slice(2)))

// A positive number of 16 bytes without leading zeros, as DER wants it.
function serial() {
  const bytes = crypto.randomBytes(16)
  bytes[0] = (bytes[0] & 0x7f) | 0x40
  return der(0x02, bytes)
}

function pem(label, body) {
  return `-----BEGIN ${label}-----\n${body.toString('base64').match(/.{1,64}/g).join('\n')}\n-----END ${label}-----\n`
}

// createCertificate answers {key, cert} as PEM. It is valid from a day ago, for
// a car whose clock is behind.
export function createCertificate(commonName, now = Date.now()) {
  const { privateKey, publicKey } = crypto.generateKeyPairSync('ec', { namedCurve: 'prime256v1', paramEncoding: 'named' })
  const name = sequence(der(0x31, sequence(COMMON_NAME, der(0x0c, Buffer.from(commonName)))))
  const body = sequence(
    der(0xa0, der(0x02, Buffer.from([2]))),
    serial(),
    ECDSA_SHA256,
    name,
    sequence(time(now - DAY), time(now + 3650 * DAY)),
    name,
    publicKey.export({ type: 'spki', format: 'der' }),
    der(0xa3, sequence(sequence(BASIC_CONSTRAINTS, TRUE, der(0x04, sequence(TRUE))))),
  )
  const signature = crypto.sign('sha256', body, privateKey)
  const cert = sequence(body, ECDSA_SHA256, der(0x03, Buffer.from([0]), signature))
  return { key: privateKey.export({ type: 'pkcs8', format: 'pem' }), cert: pem('CERTIFICATE', cert) }
}
