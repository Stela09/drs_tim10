interface Props {
  value: number | null
  onChange?: (value: number) => void
  disabled?: boolean
}

// Prikaz ocene 1-5. Ako je prosleđen onChange, zvezdice se mogu birati.
export default function StarRating({ value, onChange, disabled }: Props) {
  return <span className="stars" role={onChange ? "radiogroup" : "img"} aria-label={"Ocena " + (value ?? 0) + " od 5"}>
    {[1, 2, 3, 4, 5].map(star => onChange
      ? <button key={star} type="button" className={"star" + (value !== null && star <= value ? " on" : "")}
          onClick={() => onChange(star)} disabled={disabled} aria-label={star + " od 5"}
          role="radio" aria-checked={value === star}>★</button>
      : <span key={star} className={"star" + (value !== null && star <= Math.round(value) ? " on" : "")}>★</span>)}
  </span>
}
