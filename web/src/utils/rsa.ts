import Encrypt from 'encryptlong'

const resolveRuntimePublicKey = (value: string | undefined): string => {
  const key = (value || '').replace(/\\n/g, '\n').trim()
  const body = key
    .replace('-----BEGIN PUBLIC KEY-----', '')
    .replace('-----END PUBLIC KEY-----', '')
    .replace(/\s/g, '')

  if (
    !key.startsWith('-----BEGIN PUBLIC KEY-----') ||
    !key.endsWith('-----END PUBLIC KEY-----') ||
    body.length < 256 ||
    !/^[A-Za-z0-9+/=]+$/.test(body)
  ) {
    throw new Error('VITE_SMART_RICE_RSA_PUBLIC_KEY is missing or malformed')
  }
  return key
}

/** RSA 公钥由构建/运行环境注入，避免环境密钥轮换绑定到 tracked source。 */
export const RSA_PUBLIC_KEY = resolveRuntimePublicKey(
  import.meta.env.VITE_SMART_RICE_RSA_PUBLIC_KEY
)

/**
 * 公钥加密（支持长文本）
 */
export const encryptByPublicKey = (plainText: string): string => {
  const encryptor = new (Encrypt as any)()
  encryptor.setPublicKey(RSA_PUBLIC_KEY)
  const encrypted = encryptor.encryptLong(plainText)
  if (!encrypted) throw new Error('RSA encryption failed')
  return encrypted
}

