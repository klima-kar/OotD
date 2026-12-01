import { PageLayout, SharedLayout } from "./quartz/cfg"
import * as Component from "./quartz/components"
import { QuartzComponentProps } from "./quartz/components/types"

const isHome = (page: QuartzComponentProps) => page.fileData.slug === "index"
const notHome = (page: QuartzComponentProps) => !isHome(page)

const homePage = Component.HomePage({
  // WHY: Timeline.md has no frontmatter (rpg-tools export-context hands its preamble to rpgnotes).
  covers: { Timeline: "assets/sessions/080/tapniecie_mount_volkan_1.webp" },
  partyTitle: "Bohaterowie Przepowiedni",
  sectionsTitle: "Kronika Thylei",
  footerHtml:
    "Cała wiki to pliki Markdown w publicznym repozytorium " +
    '<a href="https://github.com/klima-kar/OotD">klima-kar/OotD na GitHubie</a>. ' +
    "Możesz je sklonować albo wpuścić tam swojego agenta: sesje, postacie i miejsca leżą " +
    "w katalogu <code>content/</code>.",
})

export const sharedPageComponents: SharedLayout = {
  head: Component.Head(),
  header: [],
  afterBody: [Component.RelatedPeople(), Component.PeopleCatalog(), Component.FrontmatterTable()],
  footer: Component.Footer({
    links: {
      "Wiki na GitHubie": "https://github.com/klima-kar/OotD",
    },
  }),
}

export const defaultContentPageLayout: PageLayout = {
  beforeBody: [
    Component.ConditionalRender({
      component: Component.Breadcrumbs(),
      condition: (page) => !isHome(page),
    }),
    Component.ConditionalRender({ component: Component.ArticleTitle(), condition: notHome }),
    Component.ConditionalRender({ component: Component.ContentMeta(), condition: notHome }),
    Component.TagList(),
    Component.ConditionalRender({ component: homePage, condition: isHome }),
  ],
  left: [
    Component.PageTitle(),
    Component.MobileOnly(Component.Spacer()),
    Component.Flex({
      components: [
        {
          Component: Component.Search(),
          grow: true,
        },
        { Component: Component.Darkmode() },
        { Component: Component.ReaderMode() },
      ],
    }),
    Component.Explorer({
      filterFn: (node) => !["tags", "assets"].includes(node.slugSegment),
    }),
  ],
  right: [
    Component.ConditionalRender({ component: Component.Graph(), condition: notHome }),
    Component.ConditionalRender({
      component: Component.DesktopOnly(Component.TableOfContents()),
      condition: notHome,
    }),
    Component.ConditionalRender({ component: Component.Backlinks(), condition: notHome }),
  ],
}

export const defaultListPageLayout: PageLayout = {
  beforeBody: [Component.Breadcrumbs(), Component.ArticleTitle(), Component.ContentMeta()],
  left: [
    Component.PageTitle(),
    Component.MobileOnly(Component.Spacer()),
    Component.Flex({
      components: [
        {
          Component: Component.Search(),
          grow: true,
        },
        { Component: Component.Darkmode() },
      ],
    }),
    Component.Explorer({
      filterFn: (node) => !["tags", "assets"].includes(node.slugSegment),
    }),
  ],
  right: [],
}
