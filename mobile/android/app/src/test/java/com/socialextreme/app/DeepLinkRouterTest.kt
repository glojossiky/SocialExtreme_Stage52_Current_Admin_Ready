package com.socialextreme.app

import android.net.Uri
import com.socialextreme.app.data.live.LiveSessionPolicy
import com.socialextreme.app.deeplink.DeepLinkRouter
import com.socialextreme.app.deeplink.MobileRoute
import com.socialextreme.app.navigation.DeepLink as ShellDeepLink
import com.socialextreme.app.navigation.DeepLinkRouter as ShellDeepLinkRouter
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class DeepLinkRouterTest {
    @Test
    fun routesSupportedLinksOnTheVerifiedHost() {
        assertEquals(
            MobileRoute("post", "42"),
            DeepLinkRouter.route(Uri.parse("https://socialextreme.app/post/42")),
        )
        assertEquals(
            MobileRoute("event", "event-7"),
            DeepLinkRouter.route(Uri.parse("https://socialextreme.app/happening/event-7")),
        )
        assertEquals(
            ShellDeepLink("post", "42"),
            ShellDeepLinkRouter.parse(Uri.parse("https://socialextreme.app/post/42")),
        )
    }

    @Test
    fun rejectsUntrustedHostsAndSchemes() {
        assertNull(DeepLinkRouter.route(Uri.parse("http://socialextreme.app/post/42")))
        assertNull(DeepLinkRouter.route(Uri.parse("https://socialextreme.example/post/42")))
        assertNull(DeepLinkRouter.route(Uri.parse("https://attacker.example/post/42")))
        assertNull(ShellDeepLinkRouter.parse(Uri.parse("https://socialextreme.example/post/42")))
    }

    @Test
    fun publishingRequiresAuthenticationForEveryLiveMode() {
        assertFalse(LiveSessionPolicy.canPublish(LiveSessionPolicy.Mode.VIDEO, false))
        assertFalse(LiveSessionPolicy.canPublish(LiveSessionPolicy.Mode.RADIO, false))
        assertTrue(LiveSessionPolicy.canPublish(LiveSessionPolicy.Mode.VIDEO, true))
        assertTrue(LiveSessionPolicy.canPublish(LiveSessionPolicy.Mode.RADIO, true))
    }
}
