import { useId } from 'react'

interface Props<T extends string> {
  legend: string
  /** For a legend that only repeats the heading above it. */
  hideLegend?: boolean
  options: { value: T; title: string; text?: string }[]
  value: T | null
  onChange: (value: T) => void
}

/** One choice from a few, each explained. */
export function Choice<T extends string>(props: Props<T>) {
  const { legend, hideLegend, options, value, onChange } = props
  const name = useId()
  return (
    <fieldset className="choice">
      <legend className={hideLegend ? 'hidden' : ''}>{legend}</legend>
      <div>
        {options.map((option) => (
          <label key={option.value}>
            <input
              type="radio"
              name={name}
              required
              checked={value === option.value}
              onChange={() => onChange(option.value)}
            />
            <strong>{option.title}</strong>
            {option.text && <span>{option.text}</span>}
          </label>
        ))}
      </div>
    </fieldset>
  )
}
