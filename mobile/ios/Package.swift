// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "SocialExtreme",
    platforms: [.iOS(.v16), .macOS(.v13)],
    products: [.library(name: "SocialExtreme", targets: ["SocialExtreme"])],
    dependencies: [],
    targets: [
        .target(
            name: "SocialExtreme",
            path: "SocialExtreme",
            sources: [
                "DeepLink/DeepLinkRouter.swift",
                "Live/LiveSessionPolicy.swift",
                "Sharing/ShareRouter.swift"
            ]
        ),
        .testTarget(name: "SocialExtremeTests", dependencies: ["SocialExtreme"])
    ]
)
