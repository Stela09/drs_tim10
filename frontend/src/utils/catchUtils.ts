// Pravila se poklapaju sa proverama na serveru (catches/validation.py).
export const MAX_SPECIES = 100
export const MAX_WEIGHT_KG = 500
export const MAX_LENGTH_CM = 500

export function localToday(): string {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, "0")
  return now.getFullYear() + "-" + pad(now.getMonth() + 1) + "-" + pad(now.getDate())
}

// Datum bez vremena (GGGG-MM-DD) prikazujemo u lokalnoj zoni, da ne "pobegne" za dan.
export function formatDay(date: string): string {
  return new Date(date + "T00:00:00").toLocaleDateString("sr-Latn-RS")
}

export function validateCatch(species: string, weight: string, length: string, caughtOn: string): string {
  if (!species.trim()) return "Vrsta ribe je obavezna."
  if (species.trim().length > MAX_SPECIES) return "Vrsta ribe može imati najviše " + MAX_SPECIES + " znakova."

  const w = Number(weight)
  if (!weight.trim() || !Number.isFinite(w) || w <= 0 || w > MAX_WEIGHT_KG)
    return "Težina mora biti broj veći od 0 i najviše " + MAX_WEIGHT_KG + " kg."

  const l = Number(length)
  if (!length.trim() || !Number.isFinite(l) || l <= 0 || l > MAX_LENGTH_CM)
    return "Dužina mora biti broj veći od 0 i najviše " + MAX_LENGTH_CM + " cm."

  if (!caughtOn) return "Datum ulova je obavezan."
  if (caughtOn > localToday()) return "Datum ulova ne može biti u budućnosti."
  return ""
}

export const categoryNames = {
  povoljni: "Povoljni uslovi",
  umereni: "Umereni uslovi",
  nepovoljni: "Nepovoljni uslovi"
} as const

export const breakdownLabels = {
  wind: "Vetar (30%)",
  pressure: "Pritisak (25%)",
  rain: "Padavine (25%)",
  temp: "Temperatura (20%)"
} as const
