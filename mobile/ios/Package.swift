// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "SocialExtreme",
    platforms: [.iOS(.v16)],
    products: [.library(name: "SocialExtreme", targets: ["SocialExtreme"])],
    dependencies: [
        .package(url: "https://github.com/socketio/socket.io-client-swift.git", from: "16.0.0")
    ],
    targets: [
        .target(name: "SocialExtreme", dependencies: [.product(name: "SocketIO", package: "socket.io-client-swift")])
    ]
)
