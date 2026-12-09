// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "CopiadoraReview",
    platforms: [.macOS(.v13)],
    targets: [
        .executableTarget(
            name: "CopiadoraReview",
            path: "Sources/CopiadoraReview"
        )
    ]
)
