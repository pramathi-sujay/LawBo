import { Moon, Sun } from 'lucide-react'
import { useState } from 'react'

/** Switches between light and dark. index.html picks the theme before the page first shows. */
export function ThemeSwitch() {
  const [theme, setTheme] = useState(document.documentElement.dataset.theme)
  const other = theme === 'dark' ? 'light' : 'dark'

  function change() {
    document.documentElement.dataset.theme = other
    localStorage.setItem('theme', other)
    setTheme(other)
  }

  return (
    <button className="theme-switch" onClick={change}>
      {other === 'dark' ? <Moon size={18} aria-hidden /> : <Sun size={18} aria-hidden />}
      {other === 'dark' ? 'Dark mode' : 'Light mode'}
    </button>
  )
}
