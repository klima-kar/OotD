import { QuartzTransformerPlugin } from "../types"
import { Root } from "mdast"
import { visit } from "unist-util-visit"

const isPlaceholder = (url: string) => /(^|\/)placeholder\.(webp|png)$/.test(url)

interface Options {
  priority: number
}

export const OgImageExtractor: QuartzTransformerPlugin<Partial<Options>> = () => {
  return {
    name: "OgImageExtractor",
    markdownPlugins() {
      return [
        () => {
          return (tree: Root, file) => {
            if (file.data.frontmatter?.socialImage) {
              return
            }

            let foundImage: string | undefined

            visit(tree, (node: any) => {
              if (foundImage) return

              if (node.type === "image") {
                if (!isPlaceholder(node.url)) foundImage = node.url
                return
              }

              if (node.type === "html" && node.value.includes("<img")) {
                const srcMatch = node.value.match(/src=["'](.*?)["']/)
                if (srcMatch && !isPlaceholder(srcMatch[1])) {
                  foundImage = srcMatch[1]
                  return
                }
              }

              if (node.type === "text" || node.type === "raw") {
                const wikiMatch = node.value.match(/!\[\[(.*?)\]\]/)
                if (wikiMatch) {
                  let potentialImage = wikiMatch[1]
                  if (potentialImage.includes("|")) {
                    potentialImage = potentialImage.split("|")[0]
                  }
                  foundImage = potentialImage
                  return
                }
              }
            })

            if (foundImage) {
              if (!file.data.frontmatter) {
                file.data.frontmatter = { title: "Untitled", socialImage: foundImage } as any
              } else {
                file.data.frontmatter.socialImage = foundImage
              }
            }
          }
        },
      ]
    },
  }
}
