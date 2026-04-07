// APEX Health AI Platform — C# Desktop Analytics Workstation
// .NET 8 / WPF application for offline clinical data analysis

using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Runtime.CompilerServices;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Data;
using System.Windows.Media;
using System.Windows.Threading;
using LiveChartsCore;
using LiveChartsCore.SkiaSharpView;
using LiveChartsCore.SkiaSharpView.Painting;
using SkiaSharp;
using Microsoft.Extensions.DependencyInjection;

namespace ApexDesktop
{
    // ─── App Entry ────────────────────────────────────────────────

    public partial class App : Application
    {
        public static IServiceProvider Services { get; private set; } = null!;

        protected override void OnStartup(StartupEventArgs e)
        {
            base.OnStartup(e);

            var services = new ServiceCollection();
            services.AddHttpClient<IApexApiClient, ApexApiClient>(c => {
                c.BaseAddress = new Uri("http://localhost:8000");
                c.DefaultRequestHeaders.Add("X-APEX-Client", "desktop/1.0.0");
            });
            services.AddSingleton<MainViewModel>();
            services.AddTransient<AnalyticsViewModel>();
            services.AddTransient<PatientViewModel>();

            Services = services.BuildServiceProvider();

            var mainWindow = new MainWindow { DataContext = Services.GetRequiredService<MainViewModel>() };
            mainWindow.Show();
        }
    }

    // ─── Main Window ──────────────────────────────────────────────

    public partial class MainWindow : Window
    {
        public MainWindow()
        {
            InitializeComponent();
            Title = "APEX Analytics Workstation v1.0";
            Width  = 1400;
            Height = 900;
            Background = new SolidColorBrush(Color.FromRgb(11, 20, 55));
        }
    }

    // ─── Main View Model ──────────────────────────────────────────

    public class MainViewModel : ViewModelBase
    {
        private readonly IApexApiClient _api;
        private readonly DispatcherTimer _refreshTimer;

        public DashboardViewModel    Dashboard    { get; }
        public AnalyticsViewModel    Analytics    { get; }
        public PatientViewModel      Patients     { get; }
        public FederatedViewModel    Federated    { get; }

        private string _currentPage = "Dashboard";
        public string CurrentPage
        {
            get => _currentPage;
            set { _currentPage = value; OnPropertyChanged(); }
        }

        private bool _isLoading;
        public bool IsLoading
        {
            get => _isLoading;
            set { _isLoading = value; OnPropertyChanged(); }
        }

        public MainViewModel(IApexApiClient api)
        {
            _api       = api;
            Dashboard  = new DashboardViewModel(api);
            Analytics  = new AnalyticsViewModel(api);
            Patients   = new PatientViewModel(api);
            Federated  = new FederatedViewModel(api);

            _refreshTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(30) };
            _refreshTimer.Tick += async (_, _) => await RefreshAsync();
            _refreshTimer.Start();

            _ = LoadAsync();
        }

        public async Task LoadAsync()
        {
            IsLoading = true;
            try
            {
                await Task.WhenAll(
                    Dashboard.LoadAsync(),
                    Patients.LoadAsync()
                );
            }
            finally { IsLoading = false; }
        }

        public async Task RefreshAsync()
        {
            await Dashboard.LoadAsync();
        }
    }

    // ─── Dashboard ViewModel ──────────────────────────────────────

    public class DashboardViewModel : ViewModelBase
    {
        private readonly IApexApiClient _api;

        // Stats
        public int TotalPatients    { get => _totalPatients;    set => SetField(ref _totalPatients, value); }
        public int HighRiskCount    { get => _highRiskCount;    set => SetField(ref _highRiskCount, value); }
        public int ActiveAlerts     { get => _activeAlerts;     set => SetField(ref _activeAlerts, value); }
        public double AvgSpO2       { get => _avgSpO2;          set => SetField(ref _avgSpO2, value); }
        public string LastUpdated   { get => _lastUpdated;      set => SetField(ref _lastUpdated, value); }

        private int    _totalPatients = 0;
        private int    _highRiskCount = 0;
        private int    _activeAlerts  = 0;
        private double _avgSpO2       = 0;
        private string _lastUpdated   = "Loading…";

        // Chart data
        public ObservableCollection<ISeries> SpO2Series       { get; } = new();
        public ObservableCollection<ISeries> RiskDistSeries   { get; } = new();
        public ObservableCollection<Axis>    SpO2XAxes        { get; } = new();
        public ObservableCollection<Axis>    SpO2YAxes        { get; } = new();
        public ObservableCollection<Axis>    RiskXAxes        { get; } = new();

        public DashboardViewModel(IApexApiClient api)
        {
            _api = api;
            InitCharts();
        }

        private void InitCharts()
        {
            // SpO2 trend
            SpO2YAxes.Add(new Axis
            {
                MinLimit = 80,
                MaxLimit = 100,
                Labeler  = v => $"{v:0}%",
                LabelsPaint = new SolidColorPaint(SKColors.SlateGray),
            });

            // Risk distribution
            RiskXAxes.Add(new Axis
            {
                Labels = new[] { "Very Low", "Low", "Moderate", "High", "Critical" },
                LabelsPaint = new SolidColorPaint(SKColors.SlateGray),
            });
        }

        public async Task LoadAsync()
        {
            try
            {
                var stats  = await _api.GetDashboardStatsAsync();
                TotalPatients = stats.TotalPatients;
                HighRiskCount = stats.HighRiskCount;
                ActiveAlerts  = stats.ActiveAlerts;
                AvgSpO2       = stats.AvgSpO2;
                LastUpdated   = $"Updated {DateTime.Now:HH:mm:ss}";

                UpdateSpO2Chart(stats.SpO2History);
                UpdateRiskChart(stats.RiskDistribution);
            }
            catch (Exception ex)
            {
                LastUpdated = $"Error: {ex.Message}";
            }
        }

        private void UpdateSpO2Chart(List<SpO2DataPoint> data)
        {
            Application.Current.Dispatcher.Invoke(() =>
            {
                SpO2Series.Clear();
                if (data == null || data.Count == 0) return;

                var values = data.Select(p => (double)p.Value).ToArray();

                SpO2Series.Add(new LineSeries<double>
                {
                    Values       = values,
                    Stroke       = new SolidColorPaint(new SKColor(56, 189, 248), 2),
                    Fill         = new LinearGradientPaint(
                        new[] { new SKColor(56, 189, 248, 50), new SKColor(56, 189, 248, 0) },
                        new SKPoint(0, 0), new SKPoint(0, 1)),
                    GeometrySize = 0,
                    Name         = "SpO₂ (%)",
                    LineSmoothness = 0.6,
                });

                // 90% threshold line
                SpO2Series.Add(new LineSeries<double>
                {
                    Values       = Enumerable.Repeat(90.0, values.Length).ToArray(),
                    Stroke       = new SolidColorPaint(new SKColor(239, 68, 68), 1.5f) { PathEffect = new DashEffect(new float[] { 8, 4 }, 0) },
                    Fill         = null,
                    GeometrySize = 0,
                    Name         = "Risk Threshold (90%)",
                });
            });
        }

        private void UpdateRiskChart(RiskDistribution dist)
        {
            Application.Current.Dispatcher.Invoke(() =>
            {
                RiskDistSeries.Clear();
                if (dist == null) return;

                var colors = new[]
                {
                    new SKColor(34,  197, 94),   // Very Low — green
                    new SKColor(132, 204, 22),   // Low       — lime
                    new SKColor(234, 179, 8),    // Moderate  — yellow
                    new SKColor(249, 115, 22),   // High      — orange
                    new SKColor(239, 68,  68),   // Critical  — red
                };

                var counts = new[] { dist.VeryLow, dist.Low, dist.Moderate, dist.High, dist.Critical };

                RiskDistSeries.Add(new ColumnSeries<int>
                {
                    Values = counts,
                    Name   = "Patient Count",
                    Fill   = new LinearGradientPaint(
                        colors.Select(c => (SKColor?)c).ToArray(),
                        new SKPoint(0, 0), new SKPoint(1, 0)),
                    IgnoresBarVisualLength = false,
                    Rx = 4, Ry = 4,
                });
            });
        }
    }

    // ─── Patient ViewModel ────────────────────────────────────────

    public class PatientViewModel : ViewModelBase
    {
        private readonly IApexApiClient _api;

        public ObservableCollection<PatientRow> Patients { get; } = new();

        private string _searchText = "";
        public string SearchText
        {
            get => _searchText;
            set
            {
                SetField(ref _searchText, value);
                FilteredView?.Refresh();
            }
        }

        public ICollectionView? FilteredView { get; private set; }

        public PatientViewModel(IApexApiClient api) { _api = api; }

        public async Task LoadAsync()
        {
            var list = await _api.GetPatientsAsync();
            Application.Current.Dispatcher.Invoke(() =>
            {
                Patients.Clear();
                foreach (var p in list) Patients.Add(p);
                FilteredView = CollectionViewSource.GetDefaultView(Patients);
                FilteredView.Filter = obj =>
                {
                    if (obj is not PatientRow row) return false;
                    if (string.IsNullOrWhiteSpace(SearchText)) return true;
                    var q = SearchText.ToLower();
                    return row.StudyId.ToLower().Contains(q) ||
                           row.Country.ToLower().Contains(q) ||
                           row.RiskLevel.ToLower().Contains(q);
                };
                OnPropertyChanged(nameof(FilteredView));
            });
        }
    }

    // ─── Federated ViewModel ──────────────────────────────────────

    public class FederatedViewModel : ViewModelBase
    {
        private readonly IApexApiClient _api;

        public ObservableCollection<FederatedRoundRow> Rounds { get; } = new();
        public ObservableCollection<ISeries> AucSeries { get; } = new();

        public FederatedViewModel(IApexApiClient api) { _api = api; }

        public async Task LoadAsync()
        {
            var history = await _api.GetFederatedHistoryAsync();
            Application.Current.Dispatcher.Invoke(() =>
            {
                Rounds.Clear();
                AucSeries.Clear();

                foreach (var r in history) Rounds.Add(r);

                AucSeries.Add(new LineSeries<double>
                {
                    Values = history.Select(r => r.GlobalAuc).ToArray(),
                    Stroke = new SolidColorPaint(new SKColor(56, 189, 248), 2),
                    Fill   = null,
                    GeometrySize = 0,
                    Name = "Global AUC",
                    LineSmoothness = 0.5,
                });
            });
        }
    }

    // ─── Analytics ViewModel ──────────────────────────────────────

    public class AnalyticsViewModel : ViewModelBase
    {
        private readonly IApexApiClient _api;
        public AnalyticsViewModel(IApexApiClient api) { _api = api; }
    }

    // ─── API Client Interface & Implementation ────────────────────

    public interface IApexApiClient
    {
        Task<DashboardStats> GetDashboardStatsAsync();
        Task<List<PatientRow>> GetPatientsAsync();
        Task<List<FederatedRoundRow>> GetFederatedHistoryAsync();
    }

    public class ApexApiClient : IApexApiClient
    {
        private readonly HttpClient _http;
        private string?             _authToken;

        public ApexApiClient(HttpClient http) { _http = http; }

        public void SetToken(string token)
        {
            _authToken = token;
            _http.DefaultRequestHeaders.Authorization =
                new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);
        }

        public async Task<DashboardStats> GetDashboardStatsAsync()
        {
            // In production: hit the real API. Using mock data here.
            await Task.Delay(50); // Simulate network
            return GenerateMockStats();
        }

        public async Task<List<PatientRow>> GetPatientsAsync()
        {
            await Task.Delay(80);
            return GenerateMockPatients();
        }

        public async Task<List<FederatedRoundRow>> GetFederatedHistoryAsync()
        {
            await Task.Delay(60);
            return GenerateMockFedHistory();
        }

        // ── Mock Generators ──────────────────────────────────────

        private static DashboardStats GenerateMockStats()
        {
            var rng = new Random(42);
            var history = Enumerable.Range(0, 48).Select(i =>
                new SpO2DataPoint { Timestamp = DateTime.Now.AddHours(-(48 - i)), Value = (float)(91.5 + rng.NextDouble() * 4 - 2) }
            ).ToList();

            return new DashboardStats
            {
                TotalPatients    = 500,
                HighRiskCount    = 65,
                ActiveAlerts     = 12,
                AvgSpO2          = 91.2,
                SpO2History      = history,
                RiskDistribution = new RiskDistribution { VeryLow = 142, Low = 108, Moderate = 85, High = 48, Critical = 17 },
            };
        }

        private static List<PatientRow> GenerateMockPatients()
        {
            var levels = new[] { "very_low", "low", "moderate", "high", "critical" };
            var countries = new[] { "NP", "CN", "IN", "BO", "PE" };
            var rng = new Random(42);
            return Enumerable.Range(1, 50).Select(i => new PatientRow
            {
                StudyId    = $"APX-{1000 + i:D4}",
                Age        = 20 + rng.Next(55),
                Gender     = rng.Next(2) == 0 ? "Male" : "Female",
                AltitudeM  = (int)new[] { 3500, 4000, 4200, 4500, 5000, 5500 }[rng.Next(6)],
                Country    = countries[rng.Next(countries.Length)],
                LatestSpO2 = (float)(88 + rng.NextDouble() * 10),
                RiskLevel  = levels[rng.Next(levels.Length)],
            }).ToList();
        }

        private static List<FederatedRoundRow> GenerateMockFedHistory()
        {
            var rng = new Random(42);
            double auc = 0.72;
            return Enumerable.Range(1, 30).Select(i =>
            {
                auc = Math.Min(0.97, auc + Math.Max(0, 0.008 + (rng.NextDouble() - 0.5) * 0.006));
                return new FederatedRoundRow
                {
                    RoundNumber  = i,
                    Algorithm    = "FedProx",
                    NParticipants = 3 + rng.Next(5),
                    TotalSamples = 1500 + rng.Next(1500),
                    GlobalAuc    = auc,
                    GlobalLoss   = Math.Max(0.1, 2.0 - i * 0.05 + (rng.NextDouble() - 0.5) * 0.04),
                    Status       = "completed",
                };
            }).ToList();
        }
    }

    // ─── Data Models ──────────────────────────────────────────────

    public record DashboardStats
    {
        public int TotalPatients             { get; init; }
        public int HighRiskCount             { get; init; }
        public int ActiveAlerts              { get; init; }
        public double AvgSpO2               { get; init; }
        public List<SpO2DataPoint> SpO2History   { get; init; } = new();
        public RiskDistribution RiskDistribution  { get; init; } = new();
    }

    public record SpO2DataPoint  { public DateTime Timestamp { get; set; } public float Value { get; set; } }
    public record RiskDistribution { public int VeryLow { get; set; } public int Low { get; set; } public int Moderate { get; set; } public int High { get; set; } public int Critical { get; set; } }

    public class PatientRow
    {
        public string StudyId     { get; set; } = "";
        public int    Age         { get; set; }
        public string Gender      { get; set; } = "";
        public int    AltitudeM   { get; set; }
        public string Country     { get; set; } = "";
        public float  LatestSpO2  { get; set; }
        public string RiskLevel   { get; set; } = "";
    }

    public class FederatedRoundRow
    {
        public int    RoundNumber   { get; set; }
        public string Algorithm     { get; set; } = "";
        public int    NParticipants { get; set; }
        public int    TotalSamples  { get; set; }
        public double GlobalAuc     { get; set; }
        public double GlobalLoss    { get; set; }
        public string Status        { get; set; } = "";
    }

    // ─── Base ViewModel ───────────────────────────────────────────

    public abstract class ViewModelBase : INotifyPropertyChanged
    {
        public event PropertyChangedEventHandler? PropertyChanged;

        protected void OnPropertyChanged([CallerMemberName] string? name = null)
            => PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));

        protected bool SetField<T>(ref T field, T value, [CallerMemberName] string? name = null)
        {
            if (EqualityComparer<T>.Default.Equals(field, value)) return false;
            field = value;
            OnPropertyChanged(name);
            return true;
        }
    }
}
