// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "ApexHealth",
    platforms: [.iOS(.v16)],
    products: [
        .executable(name: "ApexHealth", targets: ["ApexHealth"])
    ],
    dependencies: [],
    targets: [
        .executableTarget(
            name: "ApexHealth",
            path: "Sources",
            swiftSettings: [
                .unsafeFlags(["-strict-concurrency=complete"])
            ]
        )
    ]
)
