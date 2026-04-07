# APEX Health AI Platform — R Statistical Analysis
# Survival analysis, bioinformatics, and advanced statistical modeling
# for high-altitude health data

library(survival)
library(survminer)
library(ggplot2)
library(dplyr)
library(tidyr)
library(broom)
library(pROC)
library(lme4)
library(corrplot)
library(ggfortify)
library(gridExtra)
library(RColorBrewer)
library(jsonlite)

# ─── Configuration ────────────────────────────────────────────────
set.seed(42)
OUTPUT_DIR <- "output/survival_analysis"
dir.create(OUTPUT_DIR, recursive = TRUE, showWarnings = FALSE)


# ─── Synthetic Data Generation ────────────────────────────────────
generate_altitude_cohort <- function(n = 500) {
  set.seed(42)

  # Simulate high-altitude expedition cohort
  df <- data.frame(
    subject_id    = paste0("APX-", sprintf("%04d", 1:n)),
    age           = round(rnorm(n, 38, 12)),
    gender        = factor(sample(c("male", "female"), n, replace = TRUE, prob = c(0.6, 0.4))),
    altitude_m    = sample(c(3500, 4000, 4200, 4500, 5000, 5500), n, replace = TRUE,
                           prob = c(0.15, 0.20, 0.20, 0.20, 0.15, 0.10)),
    smoking       = factor(sample(c("never", "former", "current"), n, replace = TRUE,
                                  prob = c(0.55, 0.25, 0.20))),
    prior_ams     = rbinom(n, 1, 0.30),
    adapted       = rbinom(n, 1, 0.12),  # Tibetan/Andean genetic adaptation
    bmi           = rnorm(n, 23.5, 3.5),
    spo2_baseline = pmax(70, rnorm(n, 95 - (altitude_m_vec <- sample(c(3500, 4000, 4200, 4500, 5000, 5500),
                                                                       n, replace=TRUE, prob=c(0.15,0.20,0.20,0.20,0.15,0.10))),
                                   1.5) - (altitude_m_vec - 2500) * 0.0018),
    acetazolamide = rbinom(n, 1, 0.45),
    exercise_level = sample(c("sedentary", "moderate", "active"), n, replace = TRUE,
                             prob = c(0.30, 0.40, 0.30))
  )

  # Fix altitude-correlated SpO2
  df$altitude_m    <- df$altitude_m
  df$spo2_baseline <- pmax(72, 99 - df$altitude_m * 0.0018 + rnorm(n, 0, 1.5))

  # Generate time-to-AMS (days), censoring after 14 days
  log_hazard <- -3.5 +
    0.0006 * pmax(0, df$altitude_m - 2500) +
    0.012  * pmax(0, df$age - 40) +
    0.4    * (df$smoking == "current") +
    0.8    * df$prior_ams +
    -1.2   * df$adapted +
    -0.6   * df$acetazolamide +
    0.3    * (df$bmi > 28) +
    rnorm(n, 0, 0.4)

  hazard      <- exp(log_hazard)
  time_raw    <- rexp(n, rate = hazard)
  df$time_ams <- pmin(time_raw, 14)
  df$event_ams <- as.integer(time_raw <= 14)  # 1 = AMS event, 0 = censored

  # Generate HAPE events (rarer)
  hazard_hape   <- hazard * 0.15
  time_hape_raw <- rexp(n, rate = hazard_hape)
  df$time_hape  <- pmin(time_hape_raw, 14)
  df$event_hape <- as.integer(time_hape_raw <= 14)

  return(df)
}


# ─── Kaplan-Meier Analysis ────────────────────────────────────────
run_km_analysis <- function(df) {
  cat("\n── Kaplan-Meier Analysis ─────────────────────────────────\n")

  # Overall KM for AMS
  km_overall <- survfit(Surv(time_ams, event_ams) ~ 1, data = df)
  cat(sprintf("Median time to AMS: %.1f days (95 CI: %.1f–%.1f)\n",
              summary(km_overall)$table["median"],
              summary(km_overall)$table["0.95LCL"],
              summary(km_overall)$table["0.95UCL"]))

  # KM by altitude group
  df$altitude_group <- cut(df$altitude_m,
                           breaks = c(0, 4000, 4500, Inf),
                           labels = c("≤4000m", "4001–4500m", ">4500m"))
  km_altitude <- survfit(Surv(time_ams, event_ams) ~ altitude_group, data = df)

  # Log-rank test
  lr_test <- survdiff(Surv(time_ams, event_ams) ~ altitude_group, data = df)
  cat(sprintf("Log-rank test (altitude groups): χ² = %.2f, p = %.4f\n",
              lr_test$chisq, 1 - pchisq(lr_test$chisq, df = length(lr_test$n) - 1)))

  # KM by acetazolamide use
  km_drug <- survfit(Surv(time_ams, event_ams) ~ acetazolamide, data = df)
  lr_drug  <- survdiff(Surv(time_ams, event_ams) ~ acetazolamide, data = df)
  cat(sprintf("Log-rank test (acetazolamide): χ² = %.2f, p = %.4f\n",
              lr_drug$chisq, 1 - pchisq(lr_drug$chisq, df = 1)))

  return(list(
    km_overall  = km_overall,
    km_altitude = km_altitude,
    km_drug     = km_drug,
    lr_altitude = lr_test,
    lr_drug     = lr_drug
  ))
}


# ─── Cox Proportional Hazards Model ──────────────────────────────
run_cox_model <- function(df) {
  cat("\n── Cox Proportional Hazards Model ───────────────────────\n")

  # Full model
  cox_full <- coxph(
    Surv(time_ams, event_ams) ~
      altitude_m + age + gender + smoking + prior_ams +
      adapted + acetazolamide + bmi + spo2_baseline,
    data = df
  )

  cox_summary <- summary(cox_full)
  cat(sprintf("Model concordance (C-index): %.3f (se=%.3f)\n",
              cox_summary$concordance[1], cox_summary$concordance[2]))
  cat(sprintf("Likelihood ratio test: p = %.4e\n", cox_summary$logtest[3]))
  cat(sprintf("AIC: %.1f\n", AIC(cox_full)))

  # Print HR table
  hr_table <- as.data.frame(cox_summary$conf.int)
  hr_table$variable <- rownames(hr_table)
  hr_table$pval     <- cox_summary$coefficients[, "Pr(>|z|)"]
  cat("\nHazard Ratios:\n")
  for (i in 1:nrow(hr_table)) {
    cat(sprintf("  %-25s HR = %5.3f (95 CI: %5.3f–%5.3f), p = %.4f\n",
                hr_table$variable[i],
                hr_table[i, "exp(coef)"],
                hr_table[i, "lower .95"],
                hr_table[i, "upper .95"],
                hr_table$pval[i]))
  }

  # Test proportional hazards assumption
  ph_test <- cox.zph(cox_full)
  cat("\nProportional hazards test (Schoenfeld residuals):\n")
  global_p <- ph_test$table[nrow(ph_test$table), "p"]
  cat(sprintf("  Global PH test: χ² = %.2f, p = %.4f %s\n",
              ph_test$table[nrow(ph_test$table), "chisq"],
              global_p,
              ifelse(global_p < 0.05, "⚠ PH assumption violated", "✓ PH assumption met")))

  return(list(cox_full = cox_full, ph_test = ph_test, hr_table = hr_table))
}


# ─── Mixed-Effects Model for Repeated Measurements ───────────────
run_mixed_effects <- function() {
  cat("\n── Linear Mixed-Effects: SpO2 Trajectory ─────────────────\n")

  # Generate longitudinal SpO2 data
  n_subjects <- 100
  n_timepoints <- 14

  long_df <- expand.grid(
    subject_id = paste0("APX-", sprintf("%04d", 1:n_subjects)),
    day = 0:n_timepoints
  )
  long_df$altitude_m <- rep(sample(c(3500, 4000, 4500, 5000), n_subjects, replace=TRUE),
                             each = n_timepoints + 1)
  long_df$adapted    <- rep(rbinom(n_subjects, 1, 0.15), each = n_timepoints + 1)
  long_df$subject_effect <- rep(rnorm(n_subjects, 0, 1.5), each = n_timepoints + 1)

  # SpO2 acclimatization model
  long_df <- long_df %>%
    mutate(
      baseline_spo2 = 99 - altitude_m * 0.0018 + adapted * 2.0,
      recovery      = (1 - exp(-day / 7)) * 3.5 * (1 + adapted * 0.4),
      SpO2          = baseline_spo2 + recovery + subject_effect + rnorm(n(), 0, 1.0)
    ) %>%
    mutate(SpO2 = pmin(100, pmax(70, SpO2)))

  # Fit mixed-effects model
  model_lme <- lmer(
    SpO2 ~ day * altitude_m + adapted + (day | subject_id),
    data = long_df,
    REML = FALSE,
    control = lmerControl(optimizer = "bobyqa")
  )

  model_sum <- summary(model_lme)
  cat("Fixed effects:\n")
  fe <- as.data.frame(model_sum$coefficients)
  for (i in 1:nrow(fe)) {
    cat(sprintf("  %-30s β = %7.4f (SE = %.4f)\n",
                rownames(fe)[i], fe[i, "Estimate"], fe[i, "Std. Error"]))
  }

  return(list(model = model_lme, data = long_df))
}


# ─── ROC Analysis for Risk Prediction ────────────────────────────
run_roc_analysis <- function(df) {
  cat("\n── ROC Analysis for AMS Risk Score ──────────────────────\n")

  # Construct composite risk score
  df$risk_score <- with(df,
    0.0006 * pmax(0, altitude_m - 2500) +
    0.012  * pmax(0, age - 40) +
    0.4    * (smoking == "current") +
    0.8    * prior_ams -
    1.2    * adapted -
    0.6    * acetazolamide +
    rnorm(nrow(df), 0, 0.2)
  )
  # Normalize to [0, 1]
  df$risk_score <- plogis(df$risk_score)

  roc_obj <- roc(df$event_ams, df$risk_score, quiet = TRUE)

  cat(sprintf("AUC = %.3f (95 CI: %.3f–%.3f)\n",
              auc(roc_obj),
              ci.auc(roc_obj)[1],
              ci.auc(roc_obj)[3]))

  # Optimal threshold (Youden's J)
  best_thresh <- coords(roc_obj, "best", ret = c("threshold", "sensitivity", "specificity"),
                        best.method = "youden")
  cat(sprintf("Optimal threshold: %.3f | Sensitivity: %.3f | Specificity: %.3f\n",
              best_thresh$threshold, best_thresh$sensitivity, best_thresh$specificity))

  return(list(roc = roc_obj, df = df, best_threshold = best_thresh))
}


# ─── Plots ────────────────────────────────────────────────────────
create_plots <- function(df, km_results, cox_results, roc_results) {
  cat("\n── Generating Plots ──────────────────────────────────────\n")

  palette <- c("#E63946", "#457B9D", "#1D3557", "#A8DADC", "#F1FAEE")

  # 1. KM curve by altitude group
  df$altitude_group <- cut(df$altitude_m,
    breaks = c(0, 4000, 4500, Inf),
    labels = c("≤4000m", "4001–4500m", ">4500m"))

  p1 <- ggsurvplot(
    km_results$km_altitude,
    data       = df,
    palette    = palette[1:3],
    conf.int   = TRUE,
    pval       = TRUE,
    risk.table = TRUE,
    title      = "Time to AMS by Altitude Group",
    xlab       = "Days at Altitude",
    ylab       = "AMS-Free Probability",
    legend.title = "Altitude Group",
    ggtheme    = theme_minimal(base_size = 12)
  )

  ggsave(file.path(OUTPUT_DIR, "km_altitude_groups.png"), plot = p1$plot,
         width = 10, height = 7, dpi = 150)

  # 2. Forest plot of HR
  hr_df <- cox_results$hr_table %>%
    rename(HR = `exp(coef)`, CI_low = `lower .95`, CI_high = `upper .95`) %>%
    mutate(sig = pval < 0.05)

  p2 <- ggplot(hr_df, aes(x = HR, y = reorder(variable, HR), color = sig)) +
    geom_point(size = 3) +
    geom_errorbarh(aes(xmin = CI_low, xmax = CI_high), height = 0.3) +
    geom_vline(xintercept = 1, linetype = "dashed", color = "gray50") +
    scale_color_manual(values = c("gray60", "#E63946"), labels = c("p≥0.05", "p<0.05")) +
    scale_x_log10() +
    labs(title = "Forest Plot: Cox PH Hazard Ratios",
         x = "Hazard Ratio (log scale)", y = NULL, color = NULL) +
    theme_minimal(base_size = 11) +
    theme(legend.position = "bottom")

  ggsave(file.path(OUTPUT_DIR, "cox_forest_plot.png"), plot = p2,
         width = 8, height = 6, dpi = 150)

  # 3. ROC Curve
  roc_df <- data.frame(
    specificity = rev(roc_results$roc$specificities),
    sensitivity = rev(roc_results$roc$sensitivities)
  )

  p3 <- ggplot(roc_df, aes(x = 1 - specificity, y = sensitivity)) +
    geom_line(color = "#E63946", linewidth = 1.2) +
    geom_abline(slope = 1, intercept = 0, linetype = "dashed", color = "gray60") +
    annotate("text", x = 0.65, y = 0.25,
             label = sprintf("AUC = %.3f", as.numeric(auc(roc_results$roc))),
             size = 5, color = "#1D3557", fontface = "bold") +
    labs(title = "ROC Curve — AMS Risk Score",
         x = "1 - Specificity (FPR)", y = "Sensitivity (TPR)") +
    theme_minimal(base_size = 12)

  ggsave(file.path(OUTPUT_DIR, "roc_curve.png"), plot = p3,
         width = 6, height = 6, dpi = 150)

  cat(sprintf("✓ Plots saved to: %s\n", OUTPUT_DIR))
}


# ─── Export Results to JSON ───────────────────────────────────────
export_results <- function(km_results, cox_results, roc_results) {
  hr_table <- cox_results$hr_table
  results  <- list(
    analysis_date = as.character(Sys.time()),
    cox_cindex    = summary(cox_results$cox_full)$concordance[1],
    cox_aic       = AIC(cox_results$cox_full),
    auc_roc       = as.numeric(auc(roc_results$roc)),
    auc_ci_low    = as.numeric(ci.auc(roc_results$roc)[1]),
    auc_ci_high   = as.numeric(ci.auc(roc_results$roc)[3]),
    optimal_threshold = roc_results$best_threshold$threshold,
    hazard_ratios = lapply(1:nrow(hr_table), function(i) list(
      variable  = hr_table$variable[i],
      hr        = hr_table[i, "exp(coef)"],
      ci_low    = hr_table[i, "lower .95"],
      ci_high   = hr_table[i, "upper .95"],
      pval      = hr_table$pval[i]
    ))
  )
  output_path <- file.path(OUTPUT_DIR, "survival_analysis_results.json")
  write_json(results, output_path, pretty = TRUE, auto_unbox = TRUE)
  cat(sprintf("✓ JSON results saved to: %s\n", output_path))
  return(results)
}


# ─── Main ─────────────────────────────────────────────────────────
main <- function() {
  cat("╔════════════════════════════════════════════════════════╗\n")
  cat("║  APEX — R Statistical Analysis Engine                  ║\n")
  cat("║  High-Altitude Health Survival Analysis                ║\n")
  cat("╚════════════════════════════════════════════════════════╝\n\n")

  df         <- generate_altitude_cohort(n = 500)
  km_results <- run_km_analysis(df)
  cox_results <- run_cox_model(df)
  lme_results <- run_mixed_effects()
  roc_results <- run_roc_analysis(df)
  create_plots(df, km_results, cox_results, roc_results)
  results     <- export_results(km_results, cox_results, roc_results)

  cat("\n✅ Analysis complete.\n")
  invisible(results)
}

main()
