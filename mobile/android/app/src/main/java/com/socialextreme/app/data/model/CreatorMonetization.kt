package com.socialextreme.app.data.model

data class CreatorMoneySummary(val settledMinor: Long, val pendingMinor: Long, val availableMinor: Long, val activeSubscribers: Int)
data class CreatorDashboard(val username: String, val displayTitle: String, val monthlyPriceMinor: Long, val summary: CreatorMoneySummary)
