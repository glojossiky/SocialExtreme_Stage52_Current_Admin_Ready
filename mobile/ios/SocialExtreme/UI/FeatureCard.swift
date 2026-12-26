import SwiftUI
struct FeatureCard: View {
    let title: String; let subtitle: String
    var body: some View { VStack(alignment: .leading, spacing: 8) { Text(title).font(.headline); Text(subtitle).font(.subheadline).foregroundStyle(.secondary) }.frame(maxWidth: .infinity, alignment: .leading).padding().background(.thinMaterial).clipShape(RoundedRectangle(cornerRadius: 16)) }
}
