export async function api<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url,options)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail=body?.detail
    throw new Error(typeof detail === 'string' ? detail : 'The local server could not complete this request.')
  }
  return response.json() as Promise<T>
}

export const post = (body: unknown): RequestInit => ({
  method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
})
