import SwiftUI

struct CreatorStudioView: View {
    @State private var dashboard = "Loading Creator Studio…"
    @State private var busy = false
    var body: some View {
        List {
            Section { Text("One control center for memberships, paid content, live monetization, analytics and payouts.") }
            Section("Dashboard") { Text(dashboard).font(.footnote.monospaced()); Button(busy ? "Refreshing…" : "Refresh") { refresh() }.disabled(busy) }
            Section("Monetization") {
                Button("Membership tiers") { createTier() }
                Button("Exclusive content") { dashboard = "Attach an existing post to a membership tier using the Creator Studio API." }
                Button("Promotional offer") { createOffer() }
                Button("Analytics") { loadAnalytics() }
            }
            Section { Text("Financial actions remain server-authoritative. The app never edits balances, token ledgers or payout state locally.").font(.caption) }
        }.navigationTitle("Creator Studio Pro").task { refresh() }
    }
    private func refresh(){ busy=true; Task { do { let d=try await MobileAPI.shared.get(path:"/creator-studio/api/dashboard"); dashboard=String(data:d,encoding:.utf8) ?? "Dashboard" } catch { dashboard="Creator Studio unavailable: \(error.localizedDescription)" }; busy=false } }
    private func createTier(){ Task { do { _=try await MobileAPI.shared.post(path:"/creator-studio/api/tiers",body:["name":"Supporter","price_minor":500000,"benefits":["Supporter badge","Exclusive posts"]]); refresh() } catch { dashboard="Could not create tier: \(error.localizedDescription)" } } }
    private func createOffer(){ Task { do { _=try await MobileAPI.shared.post(path:"/creator-studio/api/offer",body:["code":"WELCOME10","title":"Welcome supporter offer","discount_bps":1000]); refresh() } catch { dashboard="Could not create offer: \(error.localizedDescription)" } } }
    private func loadAnalytics(){ Task { do { let d=try await MobileAPI.shared.get(path:"/creator-studio/api/analytics"); dashboard=String(data:d,encoding:.utf8) ?? "Analytics" } catch { dashboard="Analytics unavailable" } } }
}
