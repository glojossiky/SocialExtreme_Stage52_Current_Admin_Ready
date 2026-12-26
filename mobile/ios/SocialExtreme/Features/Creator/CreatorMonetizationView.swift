import SwiftUI

struct CreatorMonetizationSummary { let settledMinor:Int; let pendingMinor:Int; let availableMinor:Int; let activeSubscribers:Int }

struct CreatorMonetizationView: View {
    var summary = CreatorMonetizationSummary(settledMinor: 0, pendingMinor: 0, availableMinor: 0, activeSubscribers: 0)
    var body: some View {
        List {
            Section("Creator earnings") {
                Text("Available: ₦\(Double(summary.availableMinor) / 100.0, specifier: "%.2f")")
                Text("Settled: ₦\(Double(summary.settledMinor) / 100.0, specifier: "%.2f")")
                Text("Pending: ₦\(Double(summary.pendingMinor) / 100.0, specifier: "%.2f")")
                Text("Active supporters: \(summary.activeSubscribers)")
            }
            Section {
                Button("Manage subscriptions") { }
                Button("Request payout") { }
            }
            Section { Text("Balances and payment status are controlled by the Social Extreme server. Provider checkout must never expose card credentials to the app.").font(.footnote) }
        }.navigationTitle("Creator Monetization")
    }
}
