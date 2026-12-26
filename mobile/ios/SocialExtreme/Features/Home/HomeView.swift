import SwiftUI

struct HomeView: View {
    @State private var feedText = "Loading your feed…"
    @State private var composer = ""
    @State private var publishing = false
    @State private var status = ""
    var body: some View {
        ScrollView { VStack(alignment:.leading, spacing:16) {
            Text("Social Extreme").font(.largeTitle.bold())
            Text("Your social world").foregroundStyle(.secondary)
            GroupBox("Create a post") {
                VStack(alignment:.leading, spacing:10) {
                    TextEditor(text:$composer).frame(minHeight:100).overlay(RoundedRectangle(cornerRadius:8).stroke(.secondary.opacity(0.25)))
                    HStack { Button(publishing ? "Publishing…" : "Post") { Task { await publish() } }.buttonStyle(.borderedProminent).disabled(publishing || composer.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty); Text(status).foregroundStyle(.secondary) }
                }
            }
            HStack { NavigationLink("Live", destination: LiveView()); NavigationLink("Podcast", destination: PodcastView()); NavigationLink("Radio", destination: RadioView()) }.buttonStyle(.borderedProminent)
            Text("Latest Feed").font(.title2.bold())
            FeatureCard(title:"Personalized feed",subtitle:feedText)
            FeatureCard(title:"Everything in one app",subtitle:"Messages • Exchange Zone • Happening • Creator Studio")
        }.padding() }.navigationTitle("Home").task { await loadFeed() }
    }
    private func loadFeed() async { do { let data=try await MobileAPI.shared.feed(); feedText=String(data:data,encoding:.utf8) ?? "Feed loaded" } catch { feedText="Unable to load feed" } }
    private func publish() async { publishing=true; status=""; do { _=try await MobileAPI.shared.createPost(body:composer); composer=""; status="Published"; await loadFeed() } catch { status="Publish failed" }; publishing=false }
}
