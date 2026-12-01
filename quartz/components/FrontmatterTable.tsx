import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
import style from "./styles/frontmatterTable.scss"
import { classNames } from "../util/lang"
import { JSX } from "preact"
import { t } from "../util/site"

interface FrontmatterTableOptions {
  excludeFields: string[]
  hideWhenEmpty: boolean
  title: string
}

const defaultOptions: FrontmatterTableOptions = {
  excludeFields: [
    "title",
    "tags",
    "aliases",
    "cssclasses",
    "draft",
    "cover",
    "description",
    "socialImage",
    "also_in",
    "also_label",
    "group",
    "groups",
    "expand",
    "people",
    "catalog",
  ],
  hideWhenEmpty: true,
  title: t("metadata"),
}

function formatFieldName(field: string): string {
  return field
    .replace(/([A-Z])/g, " $1")
    .replace(/[_-]/g, " ")
    .replace(/^\w/, (c) => c.toUpperCase())
    .trim()
}

const markdownLinkRegex = /\[([^\]]+)\]\(([^)]+)\)/g

function parseMarkdownLinks(text: string): (string | JSX.Element)[] {
  const result: (string | JSX.Element)[] = []
  let lastIndex = 0
  let match

  markdownLinkRegex.lastIndex = 0

  while ((match = markdownLinkRegex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      result.push(text.slice(lastIndex, match.index))
    }
    const linkText = match[1]
    const linkUrl = match[2]
    result.push(
      <a href={linkUrl} class="internal" key={match.index}>
        {linkText}
      </a>,
    )
    lastIndex = match.index + match[0].length
  }

  if (lastIndex < text.length) {
    result.push(text.slice(lastIndex))
  }

  return result.length > 0 ? result : [text]
}

function formatFieldValue(value: unknown): string | JSX.Element | (string | JSX.Element)[] | null {
  if (value === null || value === undefined) {
    return null
  }

  if (typeof value === "boolean") {
    return value ? "Yes" : "No"
  }

  if (typeof value === "number") {
    return value.toString()
  }

  if (typeof value === "string") {
    if (markdownLinkRegex.test(value)) {
      return parseMarkdownLinks(value)
    }
    return value
  }

  if (Array.isArray(value)) {
    const formattedItems = value.map((item) => formatFieldValue(item)).filter(Boolean)
    if (formattedItems.length === 0) return null
    if (formattedItems.every((item) => typeof item === "string")) {
      return (formattedItems as string[]).join(", ")
    }
    return formattedItems.flatMap((item, i) =>
      i < formattedItems.length - 1 ? [item, ", "] : [item],
    ) as (string | JSX.Element)[]
  }

  if (typeof value === "object") {
    try {
      return JSON.stringify(value)
    } catch {
      return "[Object]"
    }
  }

  return String(value)
}

export default ((opts?: Partial<FrontmatterTableOptions>) => {
  const options: FrontmatterTableOptions = { ...defaultOptions, ...opts }

  const FrontmatterTable: QuartzComponent = ({ fileData, displayClass }: QuartzComponentProps) => {
    const frontmatter = fileData.frontmatter
    const sessionAssets = fileData.sessionAssets ?? []

    const displayableFields = frontmatter
      ? Object.entries(frontmatter).filter(([key, value]) => {
          if (options.excludeFields.includes(key)) {
            return false
          }
          const formattedValue = formatFieldValue(value)
          if (formattedValue === null || formattedValue === "") {
            return false
          }
          return true
        })
      : []

    if (options.hideWhenEmpty && displayableFields.length === 0 && sessionAssets.length === 0) {
      return null
    }

    return (
      <div class={classNames(displayClass, "frontmatter-table")}>
        {options.title && <h3>{options.title}</h3>}
        {displayableFields.length > 0 && (
          <ul class="frontmatter-list">
            {displayableFields.map(([key, value]) => {
              const formattedValue = formatFieldValue(value)
              return (
                <li class="frontmatter-entry" key={key}>
                  <span class="field-label">{formatFieldName(key)}</span>:{" "}
                  <span class="field-value">{formattedValue}</span>
                </li>
              )
            })}
          </ul>
        )}
        {sessionAssets.map((group) => (
          <div class="session-asset-group" key={group.category}>
            <h4 class="session-asset-category">{group.category}</h4>
            <ul class="session-asset-list">
              {group.files.map((f) => (
                <li class="session-asset-entry" key={f.url}>
                  <a href={f.url} class="internal">
                    {f.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    )
  }

  FrontmatterTable.css = style

  return FrontmatterTable
}) satisfies QuartzComponentConstructor
