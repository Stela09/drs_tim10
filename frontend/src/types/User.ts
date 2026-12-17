export type Role = "admin" | "author" | "fisherman"

export interface User {
  id: number
  first_name: string
  last_name: string
  email: string
  role: Role
  profile_image_url: string | null
  date_of_birth: string
  gender: string
  country: string
  street: string
  house_number: string
}
