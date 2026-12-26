import SwiftUI

struct WalletView: View {
    @State private var available: String = "Loading…"
    @State private var pending: String = "Loading…"
    @State private var message: String = ""
    var body: some View {
        List {
            Section("Available balance") {
                Text(available).font(.title2).bold()
                Text(pending).foregroundStyle(.secondary)
            }
            Section("Payments") {
                Button("Add money securely") {
                    message = "Continue through the configured payment provider checkout. Social Extreme never collects raw card CVV/PIN or full banking credentials."
                }
                if !message.isEmpty { Text(message).font(.footnote) }
            }
            Section("Financial safety") {
                Text("Balances, payment status, payouts and token transactions are controlled by the server ledger.")
            }
            Button("Refresh") { Task { await load() } }
        }.navigationTitle("Wallet & Payments").task { await load() }
    }
    private func load() async {
        do {
            let data = try await MobileAPI.shared.financialDashboard()
            let obj = try JSONSerialization.jsonObject(with: data) as? [String:Any]
            let account = obj?["account"] as? [String:Any]
            let a = (account?["available_minor"] as? NSNumber)?.doubleValue ?? 0
            let p = (account?["pending_minor"] as? NSNumber)?.doubleValue ?? 0
            available = String(format: "₦%.2f", a / 100.0)
            pending = String(format: "Pending ₦%.2f", p / 100.0)
        } catch { available = "Financial account unavailable"; pending = "" }
    }
}
