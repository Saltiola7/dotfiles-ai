import { Plugin } from "@opencode/plugin"
import { authorize } from "./vertex.ts"

export default Plugin.define({
  id: "dotfiles-ai.opencode-vertex",
  async setup(ctx) {
    await ctx.session.hook("http.request", authorize, { providerID: "google-vertex" })
  },
})
