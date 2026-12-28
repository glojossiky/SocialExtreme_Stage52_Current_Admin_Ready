import Foundation
import XCTest
@testable import SocialExtreme

final class MobileContractTests: XCTestCase {
    func testDeepLinkRouterAcceptsVerifiedApplicationHost() throws {
        let url = try XCTUnwrap(URL(string: "https://socialextreme.app/post/42"))
        XCTAssertEqual(DeepLinkRouter.route(url), .post("42"))
    }

    func testDeepLinkRouterRejectsUntrustedHostAndScheme() throws {
        let wrongHost = try XCTUnwrap(URL(string: "https://socialextreme.example/post/42"))
        let wrongScheme = try XCTUnwrap(URL(string: "http://socialextreme.app/post/42"))
        XCTAssertNil(DeepLinkRouter.route(wrongHost))
        XCTAssertNil(DeepLinkRouter.route(wrongScheme))
    }

    func testShareRouterUsesTheSameApplicationHost() throws {
        let url = try XCTUnwrap(URL(string: "https://socialextreme.app/post/42"))
        XCTAssertEqual(ShareRouter.route(url), .post(42))
    }

    func testLivePublishingRequiresAuthentication() {
        XCTAssertFalse(LiveSessionPolicy.canPublish(.video, authenticated: false))
        XCTAssertFalse(LiveSessionPolicy.canPublish(.radio, authenticated: false))
        XCTAssertTrue(LiveSessionPolicy.canPublish(.video, authenticated: true))
        XCTAssertTrue(LiveSessionPolicy.canPublish(.radio, authenticated: true))
    }
}
