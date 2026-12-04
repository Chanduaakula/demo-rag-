// Image and song URLs are absolute when stored in S3, or relative (served by our backend) otherwise.
const API = import.meta.env.VITE_API_URL || ''

export function mediaUrl(u) {
  if (!u) return ''
  return /^https?:\/\//i.test(u) ? u : `${API}${u}`
}
