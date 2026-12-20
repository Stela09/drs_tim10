import { baseURL } from "../api/apiClient"

// Vrednosti koje server čuva (engleski) i njihov prikaz korisniku.
export const waterTypes: Record<string, string> = {
  river: "Reka",
  lake: "Jezero",
  canal: "Kanal",
  sea: "More",
  gravel_pit: "Šljunkara",
  pond: "Bara",
  other: "Ostalo"
}

export const difficulties: Record<string, string> = {
  beginner: "Početnik",
  intermediate: "Srednji nivo",
  advanced: "Napredni"
}

export const tagNames: Record<string, string> = {
  night_fishing: "Noćni ribolov",
  free: "Besplatno",
  kid_friendly: "Pogodno za decu",
  permit_required: "Potrebna dozvola"
}

export function imageSrc(url: string | null | undefined): string | null {
  return url ? new URL(url, baseURL).href : null
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("sr-Latn-RS")
}

export function ratingText(average: number | null, count: number): string {
  return average === null ? "Još nema ocena" : "★ " + average.toFixed(1) + " (" + count + ")"
}
