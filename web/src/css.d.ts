import 'react'

declare module 'react' {
  // Lets a component hand a number to the stylesheet
  interface CSSProperties {
    [name: `--${string}`]: string | number
  }
}
