import { useId } from 'react'

interface Option<T> {
  value: T
  label: string
  /** How many things are behind this choice. */
  count?: number
}

interface Props<T> {
  label: string
  options: Option<T>[]
  value: T
  onChange: (value: T) => void
}

/** Two or three choices where one is always picked. */
export function Segmented<T extends string>({ label, options, value, onChange }: Props<T>) {
  const group = useId()
  return (
    <fieldset className="segmented">
      <legend className="hidden">{label}</legend>
      {options.map((option) => (
        <label key={option.value}>
          <input
            type="radio"
            name={group}
            checked={option.value === value}
            onChange={() => onChange(option.value)}
          />
          <span>
            {option.label}
            {option.count !== undefined && <small> {option.count}</small>}
          </span>
        </label>
      ))}
    </fieldset>
  )
}
