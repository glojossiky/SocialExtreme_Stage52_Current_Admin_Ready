package com.socialextreme.app.notifications

import android.content.Intent
import com.socialextreme.app.MainActivity

object NotificationActionRouter {
    fun intent(activity: MainActivity, route: String, id: String?): Intent =
        Intent(activity, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra("route", route); putExtra("id", id)
        }
}
