import { useId } from 'react'

interface Option<T> {
  value: T
  label: string
  /** Read out when the label is too short to stand alone. */
  name?: string
}

interface Props<T> {
  label: string
  options: Option<T>[]
  value: T
  onChange: (value: T) => void
}

/** Two or three choices where one is always picked. */
export function Segmented<T extends string | number>({
  label,
  options,
  value,
  onChange,
}: Props<T>) {
  const group = useId()
  return (
    <fieldset className="segmented">
      <legend className="hidden">{label}</legend>
      {options.map((option) => (
        <label key={option.value}>
          <input
            type="radio"
            name={group}
            aria-label={option.name}
            checked={option.value === value}
            onChange={() => onChange(option.value)}
          />
          <span>{option.label}</span>
        </label>
      ))}
    </fieldset>
  )
}
