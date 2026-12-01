import fs from "fs"
import path from "path"

export interface SiteLayout {
  sessions_dir: string
  session_assets_dir: string
  session_word: string
  campaign_context_file: string
  people_dir: string
  party_subdir: string
  factions_subdir: string
  npcs_subdir: string
  locations_dir: string
  items_dir: string
  home_sections: Record<string, { title: string; description: string }>
}

export interface SiteConfig {
  schema_version: number
  language: string
  layout: SiteLayout
  strings: Record<string, string>
}

export const SITE_FILE = "site.json"

function load(): SiteConfig {
  let raw: string
  try {
    raw = fs.readFileSync(SITE_FILE, "utf-8")
  } catch {
    throw new Error(`${SITE_FILE} is missing: run \`rpg-tools site sync\` in the wiki repo`)
  }
  return JSON.parse(raw) as SiteConfig
}

export const site: SiteConfig = load()
export const layout: SiteLayout = site.layout

/** An interface string, with `{name}` placeholders filled in. */
export function t(key: string, vars: Record<string, string | number> = {}): string {
  const text = site.strings[key]
  if (text === undefined) throw new Error(`${SITE_FILE} has no string "${key}"`)
  return text.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in vars ? String(vars[name]) : match,
  )
}

/** The plural form of the noun `key` (`<key>_one`, `<key>_few`, `<key>_many`) for `n`. */
export function plural(n: number, key: string): string {
  if (n === 1) return t(`${key}_one`)
  if (site.language === "pl" && takesPolishFewForm(n)) return t(`${key}_few`)
  return t(`${key}_many`)
}

function takesPolishFewForm(n: number): boolean {
  const lastDigit = n % 10
  const lastTwoDigits = n % 100
  const isTeen = lastTwoDigits >= 12 && lastTwoDigits <= 14
  return lastDigit >= 2 && lastDigit <= 4 && !isTeen
}

/** The site icon in quartz/static/: the theme's icon.svg when it has one, else icon.png. */
export const ICON_FILE = fs.existsSync(path.join("quartz", "static", "icon.svg"))
  ? "icon.svg"
  : "icon.png"

export function escapeRegex(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
}
