import { io } from "socket.io-client"
import { baseURL, tokenKey } from "../api/apiClient"

export function connectSocket(namespace: "/admin" | "/notifications") {
  return io(baseURL + namespace, {
    auth: { access_token: sessionStorage.getItem(tokenKey) }
  })
}
