import axios from "axios"

export const baseURL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:5000").replace(/\/+$/, "")
export const apiClient = axios.create({ baseURL, timeout: 12000 })
export const tokenKey = "drs_token"

apiClient.interceptors.request.use(config => {
  const token = sessionStorage.getItem(tokenKey)
  if (token) config.headers.Authorization = "Bearer " + token
  return config
})

apiClient.interceptors.response.use(response => response, error => {
  const token = sessionStorage.getItem(tokenKey)
  if (token && error.response?.status === 401 &&
      error.config?.headers?.Authorization === "Bearer " + token) {
    window.dispatchEvent(new Event("session-expired"))
  }
  return Promise.reject(error)
})

export function errorText(error: unknown): string {
  if (!axios.isAxiosError(error)) return "Došlo je do greške."
  return error.response?.data?.error || error.response?.data?.msg ||
    (error.response ? "Zahtev nije uspeo." : "Server nije dostupan. Proveri da li je Flask pokrenut.")
}

export default apiClient
