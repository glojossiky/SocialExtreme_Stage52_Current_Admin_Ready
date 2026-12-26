import SwiftUI
struct MessagesView: View { @State private var search=""; var body: some View { List { TextField("Search conversations",text:$search); FeatureCard(title:"Real-time messaging",subtitle:"Socket.IO, typing indicators, read receipts and push deep links are available."); Button("Start conversation"){} }.navigationTitle("Messages") } }
