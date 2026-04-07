// APEX Health AI Platform — Swift iOS App
// SwiftUI application for wearable integration and real-time monitoring

import SwiftUI
import HealthKit
import Combine
import Charts

// ─── App Entry Point ─────────────────────────────────────────────

@main
struct ApexHealthApp: App {
    @StateObject private var appState = AppState()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(appState)
                .preferredColorScheme(.dark)
        }
    }
}

// ─── App State ────────────────────────────────────────────────────

@MainActor
class AppState: ObservableObject {
    @Published var isAuthenticated = false
    @Published var currentUser: User? = nil
    @Published var vitals = VitalsData()

    let healthStore = HKHealthStore()
    let apiClient   = ApexAPIClient.shared
}

// ─── Content View (Root Router) ──────────────────────────────────

struct ContentView: View {
    @EnvironmentObject var appState: AppState

    var body: some View {
        Group {
            if appState.isAuthenticated {
                MainTabView()
            } else {
                LoginView()
            }
        }
        .animation(.easeInOut, value: appState.isAuthenticated)
    }
}

// ─── Main Tab View ────────────────────────────────────────────────

struct MainTabView: View {
    var body: some View {
        TabView {
            DashboardView()
                .tabItem { Label("Dashboard", systemImage: "chart.xyaxis.line") }

            VitalsView()
                .tabItem { Label("Vitals", systemImage: "heart.fill") }

            RiskAssessmentView()
                .tabItem { Label("Risk AI", systemImage: "brain.head.profile") }

            ProfileView()
                .tabItem { Label("Profile", systemImage: "person.circle") }
        }
        .accentColor(Color("ApexBlue"))
        .background(Color("Background"))
    }
}

// ─── Dashboard ────────────────────────────────────────────────────

struct DashboardView: View {
    @EnvironmentObject var appState: AppState
    @StateObject private var vm = DashboardViewModel()

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 16) {
                    // Header
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text("APEX Monitor")
                                .font(.system(size: 28, weight: .bold, design: .rounded))
                                .foregroundStyle(
                                    LinearGradient(colors: [.cyan, .blue], startPoint: .leading, endPoint: .trailing)
                                )
                            Text(Date(), format: .dateTime.weekday().month().day().hour().minute())
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                        Spacer()
                        NotificationBell(count: vm.alertCount)
                    }
                    .padding(.horizontal)

                    // Alert card
                    if vm.hasAlert {
                        AlertCard(message: vm.alertMessage, severity: vm.alertSeverity)
                            .padding(.horizontal)
                    }

                    // Vitals grid
                    VitalsGridView(vitals: appState.vitals)
                        .padding(.horizontal)

                    // Risk summary
                    RiskSummaryCard(risks: vm.risks)
                        .padding(.horizontal)

                    // SpO2 chart
                    SpO2ChartCard(history: vm.spo2History)
                        .padding(.horizontal)
                }
                .padding(.vertical)
            }
            .background(Color("Background"))
            .navigationBarHidden(true)
            .refreshable { await vm.refresh() }
        }
        .task { await vm.load() }
    }
}

// ─── Vitals Grid ─────────────────────────────────────────────────

struct VitalsGridView: View {
    let vitals: VitalsData

    private let columns = Array(repeating: GridItem(.flexible(), spacing: 10), count: 2)

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Live Vitals")
                .font(.headline)
                .foregroundColor(.white)

            LazyVGrid(columns: columns, spacing: 10) {
                VitalCell(label: "SpO₂", value: String(format: "%.1f%%", vitals.spo2),
                          color: vitals.spo2Color, icon: "wind")
                VitalCell(label: "Heart Rate", value: "\(vitals.heartRate) bpm",
                          color: .cyan, icon: "heart.fill")
                VitalCell(label: "Systolic BP", value: "\(vitals.systolicBp) mmHg",
                          color: .purple, icon: "waveform.path.ecg")
                VitalCell(label: "Altitude", value: "\(Int(vitals.altitudeM)) m",
                          color: .green, icon: "mountain.2.fill")
            }
        }
    }
}

struct VitalCell: View {
    let label: String
    let value: String
    let color: Color
    let icon: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(label)
                    .font(.caption)
                    .foregroundColor(.secondary)
                Spacer()
                Image(systemName: icon)
                    .font(.caption)
                    .foregroundColor(color)
            }
            Text(value)
                .font(.system(size: 22, weight: .bold, design: .rounded))
                .foregroundColor(color)
        }
        .padding(12)
        .background(Color("CardBackground"))
        .cornerRadius(12)
    }
}

// ─── Risk Summary Card ────────────────────────────────────────────

struct RiskSummaryCard: View {
    let risks: [RiskEntry]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("AI Risk Assessment")
                    .font(.headline)
                    .foregroundColor(.white)
                Spacer()
                Text("Powered by APEX ML")
                    .font(.caption2)
                    .foregroundColor(.secondary)
            }

            ForEach(risks) { risk in
                VStack(spacing: 4) {
                    HStack {
                        Text(risk.condition)
                            .font(.subheadline)
                            .foregroundColor(.secondary)
                        Spacer()
                        Text(String(format: "%.0f%%", risk.probability * 100))
                            .font(.subheadline)
                            .fontWeight(.semibold)
                            .foregroundColor(risk.color)
                    }
                    ProgressView(value: risk.probability)
                        .tint(risk.color)
                        .background(Color.white.opacity(0.1))
                        .clipShape(Capsule())
                }
            }
        }
        .padding(16)
        .background(Color("CardBackground"))
        .cornerRadius(16)
    }
}

// ─── SpO2 Chart Card ─────────────────────────────────────────────

struct SpO2ChartCard: View {
    let history: [SpO2Point]

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("SpO₂ History (24h)")
                .font(.headline)
                .foregroundColor(.white)

            if #available(iOS 16.0, *) {
                Chart(history) { point in
                    LineMark(
                        x: .value("Time", point.timestamp),
                        y: .value("SpO₂", point.value)
                    )
                    .foregroundStyle(.cyan)
                    .interpolationMethod(.catmullRom)

                    AreaMark(
                        x: .value("Time", point.timestamp),
                        yStart: .value("Low", 80),
                        yEnd:   .value("SpO₂", point.value)
                    )
                    .foregroundStyle(.cyan.opacity(0.1))

                    RuleMark(y: .value("Threshold", 90))
                        .lineStyle(StrokeStyle(dash: [4, 4]))
                        .foregroundStyle(.red.opacity(0.6))
                }
                .frame(height: 140)
                .chartYScale(domain: 80...100)
                .chartXAxis { AxisMarks(values: .stride(by: .hour, count: 6)) }
                .chartYAxis {
                    AxisMarks(values: [85, 90, 95, 100]) { value in
                        AxisValueLabel { Text("\(value.as(Int.self) ?? 0)%").font(.caption2) }
                        AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(.white.opacity(0.1))
                    }
                }
            } else {
                Text("Charts require iOS 16+").foregroundColor(.secondary)
            }
        }
        .padding(16)
        .background(Color("CardBackground"))
        .cornerRadius(16)
    }
}

// ─── Alert Card ───────────────────────────────────────────────────

struct AlertCard: View {
    let message: String
    let severity: AlertSeverity

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: severity == .critical ? "exclamationmark.triangle.fill" : "exclamationmark.circle.fill")
                .foregroundColor(severity.color)
            VStack(alignment: .leading, spacing: 2) {
                Text(severity == .critical ? "Critical Alert" : "Warning")
                    .font(.caption)
                    .fontWeight(.bold)
                    .foregroundColor(severity.color)
                Text(message)
                    .font(.caption2)
                    .foregroundColor(.white.opacity(0.9))
            }
            Spacer()
        }
        .padding(12)
        .background(severity.color.opacity(0.15))
        .overlay(RoundedRectangle(cornerRadius: 10).stroke(severity.color.opacity(0.4), lineWidth: 1))
        .cornerRadius(10)
    }
}

struct NotificationBell: View {
    let count: Int
    var body: some View {
        ZStack(alignment: .topTrailing) {
            Image(systemName: "bell.fill").foregroundColor(.secondary).font(.title3)
            if count > 0 {
                Text("\(count)")
                    .font(.system(size: 9, weight: .bold))
                    .foregroundColor(.white)
                    .padding(3)
                    .background(Color.red)
                    .clipShape(Circle())
                    .offset(x: 4, y: -4)
            }
        }
    }
}

// ─── ViewModels ───────────────────────────────────────────────────

@MainActor
class DashboardViewModel: ObservableObject {
    @Published var alertCount     = 2
    @Published var hasAlert       = true
    @Published var alertMessage   = "SpO₂ dropped below 90% — Consider descent or supplemental O₂."
    @Published var alertSeverity  = AlertSeverity.warning
    @Published var spo2History:   [SpO2Point]  = []
    @Published var risks:         [RiskEntry]  = []

    func load() async {
        // Generate demo data
        let now = Date()
        spo2History = (0..<48).map { i in
            let t = now.addingTimeInterval(Double(i - 48) * 1800)
            let base = 91.5 + Double.random(in: -2...2)
            return SpO2Point(timestamp: t, value: base)
        }

        risks = [
            RiskEntry(id: "ams",  condition: "AMS",       probability: 0.42, color: .yellow),
            RiskEntry(id: "hape", condition: "HAPE",      probability: 0.08, color: .green),
            RiskEntry(id: "hace", condition: "HACE",      probability: 0.04, color: .green),
            RiskEntry(id: "hyp",  condition: "Hypoxemia", probability: 0.31, color: .orange),
        ]
    }

    func refresh() async {
        await load()
    }
}

// ─── Data Models ─────────────────────────────────────────────────

struct VitalsData {
    var spo2:        Double = 91.5
    var heartRate:   Int    = 108
    var systolicBp:  Int    = 138
    var altitudeM:   Double = 4200

    var spo2Color: Color {
        switch spo2 {
        case ..<85:  return .red
        case ..<90:  return .orange
        case ..<95:  return .yellow
        default:     return .green
        }
    }
}

struct RiskEntry: Identifiable {
    let id:          String
    let condition:   String
    let probability: Double
    let color:       Color
}

struct SpO2Point: Identifiable {
    let id         = UUID()
    let timestamp: Date
    let value:     Double
}

struct User {
    let id:       String
    let email:    String
    let fullName: String
    let role:     String
}

enum AlertSeverity {
    case warning, critical
    var color: Color { self == .critical ? .red : .orange }
}

// ─── Placeholder Views ────────────────────────────────────────────

struct VitalsView:         View { var body: some View { Text("Vitals").frame(maxWidth: .infinity, maxHeight: .infinity).background(Color("Background")) } }
struct RiskAssessmentView: View { var body: some View { Text("Risk AI").frame(maxWidth: .infinity, maxHeight: .infinity).background(Color("Background")) } }
struct ProfileView:        View { var body: some View { Text("Profile").frame(maxWidth: .infinity, maxHeight: .infinity).background(Color("Background")) } }
struct LoginView:          View { var body: some View { Text("Login").frame(maxWidth: .infinity, maxHeight: .infinity).background(Color("Background")) } }

// ─── API Client ───────────────────────────────────────────────────

class ApexAPIClient {
    static let shared = ApexAPIClient()
    private init() {}

    let baseURL = "https://api.apex-health.ai"
}
