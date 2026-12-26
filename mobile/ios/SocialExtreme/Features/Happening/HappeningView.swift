import SwiftUI
struct HappeningView: View { var body: some View { ScrollView { VStack(alignment:.leading,spacing:16) { Text("Happening").font(.largeTitle.bold()); FeatureCard(title:"Mobile experience",subtitle:"Connected to the Social Extreme backend with offline, push, deep-link and background capabilities."); Button("Refresh"){} } .padding() }.navigationTitle("Happening") } }
