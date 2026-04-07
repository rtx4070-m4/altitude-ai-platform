package com.apex.health

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.animation.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.*
import androidx.compose.foundation.shape.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.draw.*
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.text.font.*
import androidx.compose.ui.text.style.*
import androidx.compose.ui.unit.*
import androidx.lifecycle.*
import androidx.navigation.NavController
import androidx.navigation.compose.*
import dagger.hilt.android.AndroidEntryPoint
import dagger.hilt.android.HiltAndroidApp
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.*
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

// ─── Application ─────────────────────────────────────────────────

@HiltAndroidApp
class ApexApplication : android.app.Application()

// ─── Main Activity ────────────────────────────────────────────────

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            ApexHealthTheme {
                ApexNavGraph()
            }
        }
    }
}

// ─── Navigation ───────────────────────────────────────────────────

@Composable
fun ApexNavGraph() {
    val navController = rememberNavController()

    NavHost(navController = navController, startDestination = "dashboard") {
        composable("dashboard")       { DashboardScreen(navController) }
        composable("vitals")          { VitalsScreen(navController) }
        composable("risk/{patientId}") { backStack ->
            val id = backStack.arguments?.getString("patientId") ?: ""
            RiskPredictionScreen(patientId = id, navController = navController)
        }
        composable("profile")         { ProfileScreen(navController) }
    }
}

// ─── Dashboard Screen ─────────────────────────────────────────────

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(navController: NavController) {
    val apexGradient = Brush.verticalGradient(
        colors = listOf(Color(0xFF0B1437), Color(0xFF0F172A))
    )

    val vitals = rememberVitalsState()

    Scaffold(
        bottomBar = { ApexBottomBar(navController) },
        containerColor = Color(0xFF0B1437),
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .background(brush = apexGradient)
                .padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item { DashboardHeader() }
            item { AlertBanner(vitals) }
            item { VitalsGrid(vitals, navController) }
            item { RiskScoreCard(navController) }
            item { AltitudeCard() }
        }
    }
}

@Composable
fun DashboardHeader() {
    val time = remember { LocalDateTime.now().format(DateTimeFormatter.ofPattern("MMM d, HH:mm")) }
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column {
            Text(
                "APEX Monitor",
                style = MaterialTheme.typography.headlineMedium,
                color = Color.White,
                fontWeight = FontWeight.Bold
            )
            Text(
                time,
                style = MaterialTheme.typography.bodySmall,
                color = Color(0xFF94A3B8)
            )
        }
        IconButton(
            onClick = {},
            modifier = Modifier
                .size(40.dp)
                .background(Color(0xFF1E293B), CircleShape)
        ) {
            Icon(Icons.Default.Notifications, contentDescription = "Alerts", tint = Color(0xFF38BDF8))
        }
    }
}

@Composable
fun AlertBanner(vitals: VitalsState) {
    if (vitals.spo2 < 90f) {
        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(containerColor = Color(0xFF7F1D1D)),
            shape = RoundedCornerShape(12.dp)
        ) {
            Row(
                modifier = Modifier.padding(12.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(Icons.Default.Warning, contentDescription = null, tint = Color(0xFFFCA5A5))
                Column {
                    Text("Critical: Low SpO₂", color = Color(0xFFFCA5A5), fontWeight = FontWeight.Bold)
                    Text(
                        "SpO₂ = ${vitals.spo2.toInt()}% — Consider immediate descent or O₂ supplementation.",
                        color = Color(0xFFFFCDD2),
                        style = MaterialTheme.typography.bodySmall
                    )
                }
            }
        }
    }
}

@Composable
fun VitalsGrid(vitals: VitalsState, navController: NavController) {
    val items = listOf(
        VitalItem("SpO₂", "${vitals.spo2.toInt()}%", vitals.spo2StatusColor, Icons.Default.Air),
        VitalItem("Heart Rate", "${vitals.heartRate} bpm", Color(0xFF38BDF8), Icons.Default.Favorite),
        VitalItem("Systolic BP", "${vitals.systolicBp} mmHg", Color(0xFFA78BFA), Icons.Default.MonitorHeart),
        VitalItem("Altitude", "${vitals.altitudeM.toInt()} m", Color(0xFF34D399), Icons.Default.Terrain),
    )

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Live Vitals", color = Color.White, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(bottom = 4.dp))
        for (row in items.chunked(2)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                row.forEach { item ->
                    VitalCard(item, modifier = Modifier.weight(1f))
                }
                if (row.size == 1) Spacer(modifier = Modifier.weight(1f))
            }
        }
    }
}

@Composable
fun VitalCard(item: VitalItem, modifier: Modifier = Modifier) {
    Card(
        modifier = modifier,
        colors = CardDefaults.cardColors(containerColor = Color(0xFF1E293B)),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(
                horizontalArrangement = Arrangement.SpaceBetween,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(item.label, color = Color(0xFF64748B), style = MaterialTheme.typography.labelSmall)
                Icon(item.icon, contentDescription = null, tint = item.color, modifier = Modifier.size(14.dp))
            }
            Text(item.value, color = item.color, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
fun RiskScoreCard(navController: NavController) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = Color(0xFF1E293B)),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("AI Risk Assessment", color = Color.White, fontWeight = FontWeight.SemiBold)
                Text("Updated 2m ago", color = Color(0xFF64748B), style = MaterialTheme.typography.labelSmall)
            }

            val risks = listOf(
                RiskEntry("AMS", 0.42f, Color(0xFFF59E0B)),
                RiskEntry("HAPE", 0.08f, Color(0xFF22C55E)),
                RiskEntry("HACE", 0.04f, Color(0xFF22C55E)),
                RiskEntry("Hypoxemia", 0.31f, Color(0xFFF97316)),
            )

            risks.forEach { entry ->
                Column {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(entry.condition, color = Color(0xFF94A3B8), style = MaterialTheme.typography.bodySmall)
                        Text("${(entry.prob * 100).toInt()}%", color = entry.color, style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.SemiBold)
                    }
                    Spacer(modifier = Modifier.height(3.dp))
                    LinearProgressIndicator(
                        progress = { entry.prob },
                        modifier = Modifier.fillMaxWidth().height(4.dp).clip(RoundedCornerShape(2.dp)),
                        color = entry.color,
                        trackColor = Color(0xFF334155)
                    )
                }
            }

            Button(
                onClick = { navController.navigate("risk/current") },
                modifier = Modifier.fillMaxWidth(),
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0EA5E9)),
                shape = RoundedCornerShape(8.dp)
            ) {
                Text("Full Risk Report", fontWeight = FontWeight.SemiBold)
            }
        }
    }
}

@Composable
fun AltitudeCard() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = Color(0xFF1E293B)),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Altitude Profile", color = Color.White, fontWeight = FontWeight.SemiBold)
            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                AltitudeStat("Current", "4,200 m", Color(0xFF34D399))
                AltitudeStat("Max Today", "4,350 m", Color(0xFFF97316))
                AltitudeStat("Gain", "+850 m", Color(0xFF38BDF8))
            }
        }
    }
}

@Composable
fun AltitudeStat(label: String, value: String, color: Color) {
    Column {
        Text(label, color = Color(0xFF64748B), style = MaterialTheme.typography.labelSmall)
        Text(value, color = color, fontWeight = FontWeight.Bold)
    }
}

@Composable
fun ApexBottomBar(navController: NavController) {
    val currentDest = navController.currentBackStackEntryAsState().value?.destination?.route
    NavigationBar(containerColor = Color(0xFF0F172A), contentColor = Color.White) {
        listOf(
            NavItem("dashboard", Icons.Default.Dashboard, "Dashboard"),
            NavItem("vitals",    Icons.Default.Favorite,  "Vitals"),
            NavItem("profile",   Icons.Default.Person,    "Profile"),
        ).forEach { item ->
            NavigationBarItem(
                selected = currentDest == item.route,
                onClick  = { navController.navigate(item.route) { launchSingleTop = true } },
                icon     = { Icon(item.icon, item.label) },
                label    = { Text(item.label, style = MaterialTheme.typography.labelSmall) },
                colors   = NavigationBarItemDefaults.colors(
                    selectedIconColor = Color(0xFF38BDF8),
                    selectedTextColor = Color(0xFF38BDF8),
                    unselectedIconColor = Color(0xFF64748B),
                    unselectedTextColor = Color(0xFF64748B),
                    indicatorColor = Color(0xFF1E293B),
                )
            )
        }
    }
}

// ─── Theme ────────────────────────────────────────────────────────

@Composable
fun ApexHealthTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = darkColorScheme(
            primary        = Color(0xFF38BDF8),
            background     = Color(0xFF0B1437),
            surface        = Color(0xFF1E293B),
            onPrimary      = Color.White,
            onBackground   = Color.White,
            onSurface      = Color.White,
        ),
        content = content
    )
}

// ─── Data Classes ─────────────────────────────────────────────────

data class VitalItem(val label: String, val value: String, val color: Color, val icon: androidx.compose.ui.graphics.vector.ImageVector)
data class RiskEntry(val condition: String, val prob: Float, val color: Color)
data class NavItem(val route: String, val icon: androidx.compose.ui.graphics.vector.ImageVector, val label: String)

// ─── Vitals State ─────────────────────────────────────────────────

data class VitalsState(
    val spo2: Float = 91.5f,
    val heartRate: Int = 108,
    val systolicBp: Int = 138,
    val altitudeM: Float = 4200f,
) {
    val spo2StatusColor: Color get() = when {
        spo2 < 85 -> Color(0xFFEF4444)
        spo2 < 90 -> Color(0xFFF97316)
        spo2 < 95 -> Color(0xFFF59E0B)
        else      -> Color(0xFF22C55E)
    }
}

@Composable
fun rememberVitalsState(): VitalsState {
    // In production: collect from ViewModel / WebSocket
    return remember { VitalsState() }
}

// ─── Placeholder screens ──────────────────────────────────────────

@Composable
fun VitalsScreen(navController: NavController) {
    Box(Modifier.fillMaxSize().background(Color(0xFF0B1437)), contentAlignment = Alignment.Center) {
        Text("Vitals History", color = Color.White)
    }
}

@Composable
fun RiskPredictionScreen(patientId: String, navController: NavController) {
    Box(Modifier.fillMaxSize().background(Color(0xFF0B1437)), contentAlignment = Alignment.Center) {
        Text("Risk Prediction: $patientId", color = Color.White)
    }
}

@Composable
fun ProfileScreen(navController: NavController) {
    Box(Modifier.fillMaxSize().background(Color(0xFF0B1437)), contentAlignment = Alignment.Center) {
        Text("Profile", color = Color.White)
    }
}
