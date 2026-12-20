// Pravila se poklapaju sa proverama na serveru (auth/routes.py i profile_routes.py).
export const maxLengths = {
  first_name: 100,
  last_name: 100,
  email: 255,
  gender: 30,
  country: 100,
  street: 150,
  house_number: 30
} as const

export const labels: Record<string, string> = {
  first_name: "Ime",
  last_name: "Prezime",
  email: "Imejl",
  password: "Lozinka",
  date_of_birth: "Datum rođenja",
  gender: "Pol",
  country: "Država",
  street: "Ulica",
  house_number: "Broj"
}

export const genders = ["Muški", "Ženski", "Drugo"]

export function validateText(field: keyof typeof maxLengths, value: string): string {
  const text = value.trim()
  if (!text) return labels[field] + " je obavezno polje."
  if (text.length > maxLengths[field]) {
    return labels[field] + " može imati najviše " + maxLengths[field] + " znakova."
  }
  if (field === "email" && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text)) return "Imejl nije ispravan."
  return ""
}

export function validateBirthDate(value: string): string {
  if (!value) return "Datum rođenja je obavezno polje."
  const date = new Date(value + "T00:00:00")
  if (Number.isNaN(date.getTime())) return "Datum rođenja nije ispravan."
  if (date.getTime() > Date.now()) return "Datum rođenja ne može biti u budućnosti."
  return ""
}

export function validatePassword(value: string): string {
  return value.length < 8 ? "Lozinka mora imati najmanje 8 znakova." : ""
}

export const maxImageBytes = 5 * 1024 * 1024
export const imageTypes = ["image/jpeg", "image/png", "image/webp"]

export function validateImage(file: File): string {
  if (!imageTypes.includes(file.type)) return "Dozvoljeni formati su JPG, PNG i WEBP."
  if (file.size > maxImageBytes) return "Slika je prevelika (najviše 5 MB)."
  return ""
}
