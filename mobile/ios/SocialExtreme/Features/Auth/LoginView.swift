import SwiftUI

struct LoginView: View {
    @State private var identifier = ""; @State private var password = ""; @State private var busy = false; @State private var error: String?
    var onSuccess: () -> Void
    var body: some View {
        Form {
            Section { Text("Social Extreme").font(.largeTitle.bold()); TextField("Email or username", text: $identifier).textInputAutocapitalization(.never); SecureField("Password", text: $password) }
            if let error { Text(error).foregroundStyle(.red) }
            Button(busy ? "Signing in…" : "Sign in") { Task { busy=true; error=nil; do { let data=try await MobileAPI.shared.login(identifier:identifier,password:password); try MobileAPI.shared.storeSession(data); busy=false; onSuccess() } catch { busy=false; error="Unable to sign in. Check your details and connection." } } }.disabled(busy || identifier.isEmpty || password.isEmpty)
        }.navigationTitle("Sign In")
    }
}
