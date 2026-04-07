#!/usr/bin/env Rscript
# APEX Health AI - R Statistical Analysis Module
# High-altitude population health statistics and bioinformatics

library(tidyverse)
library(survival)
library(survminer)
library(ggplot2)
library(limma)
library(edgeR)
library(DESeq2)
library(mixOmics)
library(FactoMineR)
library(factoextra)
library(ggsci)
library(patchwork)
library(corrplot)

set.seed(42)
cat("APEX Health AI - R Statistical Analysis\n")

# =========================================================
# 1. GENERATE SYNTHETIC HIGH-ALTITUDE POPULATION DATA
# =========================================================
generate_altitude_cohort <- function(n = 500) {
  altitude_groups <- sample(
    c("sea_level", "low_altitude", "mid_altitude", "high_altitude", "extreme_altitude"),
    n, replace = TRUE,
    prob = c(0.20, 0.25, 0.25, 0.20, 0.10)
  )
  
  altitude_m <- case_when(
    altitude_groups == "sea_level"      ~ round(runif(n, 0, 500)),
    altitude_groups == "low_altitude"   ~ round(runif(n, 500, 1500)),
    altitude_groups == "mid_altitude"   ~ round(runif(n, 1500, 3000)),
    altitude_groups == "high_altitude"  ~ round(runif(n, 3000, 4500)),
    altitude_groups == "extreme_altitude" ~ round(runif(n, 4500, 5500))
  )
  
  tibble(
    patient_id   = sprintf("PAT%04d", 1:n),
    age          = round(rnorm(n, 38, 15)) %>% pmax(18) %>% pmin(80),
    sex          = sample(c("M", "F"), n, replace = TRUE),
    altitude_m   = altitude_m,
    altitude_group = altitude_groups,
    spo2         = pmax(75, pmin(100, 98 - altitude_m * 0.003 + rnorm(n, 0, 2))),
    hemoglobin   = pmax(10, 14.2 + altitude_m * 0.001 + rnorm(n, 0, 1.5)),
    hematocrit   = hemoglobin * 3 + rnorm(n, 0, 2),
    heart_rate   = round(pmax(45, 72 + altitude_m * 0.002 + rnorm(n, 0, 10))),
    systolic_bp  = round(pmax(90, 120 + altitude_m * 0.003 + rnorm(n, 0, 15))),
    diastolic_bp = round(pmax(60, 80 + altitude_m * 0.002 + rnorm(n, 0, 10))),
    hif1a_expr   = pmax(0.5, 1 + altitude_m / 2000 + rnorm(n, 0, 0.3)),
    epo_level    = pmax(2, 12 + altitude_m / 500 + rnorm(n, 0, 3)),
    vegf_pg_ml   = pmax(50, 150 + altitude_m / 30 + rnorm(n, 0, 40)),
    ams_score    = rbinom(n, 15, pmin(0.95, 0.05 + (altitude_m > 2500) * 0.25 + rnorm(n, 0, 0.1) %>% pmax(0))),
    ams_present  = ams_score >= 3,
    days_at_altitude = round(rexp(n, 1/30)),
    birth_altitude = sample(c(0, 1500, 3000, 4000), n, replace = TRUE, prob = c(0.6, 0.2, 0.15, 0.05)),
    ethnicity    = sample(c("Han_Chinese", "Tibetan", "Andean", "Ethiopian", "European", "South_Asian"), 
                          n, replace = TRUE, prob = c(0.2, 0.15, 0.15, 0.1, 0.3, 0.1))
  )
}

cohort <- generate_altitude_cohort(500)

cat(sprintf("Generated cohort: %d patients\n", nrow(cohort)))
cat(sprintf("AMS prevalence: %.1f%%\n", mean(cohort$ams_present) * 100))
cat(sprintf("Mean altitude: %.0f m\n", mean(cohort$altitude_m)))

# =========================================================
# 2. DESCRIPTIVE STATISTICS
# =========================================================
descriptive_stats <- cohort %>%
  group_by(altitude_group) %>%
  summarize(
    n = n(),
    mean_age = mean(age),
    mean_spo2 = mean(spo2),
    mean_hemoglobin = mean(hemoglobin),
    mean_hr = mean(heart_rate),
    mean_hif1a = mean(hif1a_expr),
    mean_epo = mean(epo_level),
    ams_rate = mean(ams_present) * 100,
    .groups = "drop"
  )

cat("\n=== Descriptive Statistics by Altitude Group ===\n")
print(descriptive_stats)

# =========================================================
# 3. STATISTICAL TESTS
# =========================================================
cat("\n=== Statistical Tests ===\n")

# ANOVA for hemoglobin across altitude groups
anova_hgb <- aov(hemoglobin ~ altitude_group, data = cohort)
cat("ANOVA hemoglobin ~ altitude group:\n")
print(summary(anova_hgb))

# Chi-square for AMS by altitude group
ams_table <- table(cohort$altitude_group, cohort$ams_present)
chi_test <- chisq.test(ams_table)
cat(sprintf("\nChi-square AMS ~ altitude: χ²=%.2f, df=%d, p=%.4e\n",
            chi_test$statistic, chi_test$parameter, chi_test$p.value))

# Correlation analysis
cor_vars <- cohort %>% select(altitude_m, spo2, hemoglobin, hif1a_expr, epo_level, ams_score)
cor_matrix <- cor(cor_vars, use = "complete.obs")
cat("\n=== Correlation Matrix (altitude-health) ===\n")
print(round(cor_matrix, 3))

# =========================================================
# 4. LOGISTIC REGRESSION - AMS RISK MODEL
# =========================================================
cat("\n=== Logistic Regression: AMS Risk Factors ===\n")

ams_model <- glm(
  ams_present ~ altitude_m + age + spo2 + hemoglobin + hif1a_expr + epo_level + 
                factor(sex) + birth_altitude + days_at_altitude,
  data = cohort,
  family = binomial(link = "logit")
)

cat("AMS Logistic Regression Summary:\n")
print(summary(ams_model))
cat("\nOdds Ratios (95% CI):\n")
print(exp(cbind(OR = coef(ams_model), confint(ams_model))))

# =========================================================
# 5. SURVIVAL ANALYSIS - TIME TO AMS
# =========================================================
cat("\n=== Survival Analysis: Time to AMS Onset ===\n")

cohort_surv <- cohort %>%
  mutate(
    time_to_ams = ifelse(ams_present, 
                         pmax(1, round(rexp(n(), 1/5))), 
                         days_at_altitude + 1),
    event = as.integer(ams_present)
  )

surv_obj <- Surv(time = cohort_surv$time_to_ams, event = cohort_surv$event)
km_fit <- survfit(surv_obj ~ altitude_group, data = cohort_surv)
cat("Kaplan-Meier survival estimates:\n")
print(km_fit)

# Log-rank test
log_rank <- survdiff(surv_obj ~ altitude_group, data = cohort_surv)
cat(sprintf("\nLog-rank test: χ²=%.2f, p=%.4e\n", log_rank$chisq, 
            pchisq(log_rank$chisq, df = length(log_rank$n) - 1, lower.tail = FALSE)))

# Cox proportional hazards
cox_model <- coxph(surv_obj ~ altitude_m + age + spo2 + hemoglobin, data = cohort_surv)
cat("\nCox PH Model:\n")
print(summary(cox_model))

# =========================================================
# 6. PRINCIPAL COMPONENT ANALYSIS  
# =========================================================
cat("\n=== PCA of Physiological + Biomarker Variables ===\n")

pca_data <- cohort %>%
  select(altitude_m, age, spo2, hemoglobin, hematocrit, heart_rate, 
         systolic_bp, hif1a_expr, epo_level, vegf_pg_ml) %>%
  scale()

pca_result <- prcomp(pca_data, center = FALSE, scale. = FALSE)
variance_explained <- summary(pca_result)$importance[2,] * 100

cat(sprintf("PC1 explains %.1f%% variance\n", variance_explained[1]))
cat(sprintf("PC2 explains %.1f%% variance\n", variance_explained[2]))
cat(sprintf("First 5 PCs explain %.1f%% total variance\n", sum(variance_explained[1:5])))

# =========================================================
# 7. SIMULATED DIFFERENTIAL EXPRESSION ANALYSIS
# =========================================================
cat("\n=== Differential Expression Analysis (HIF pathway) ===\n")

n_genes <- 5000
n_samples_high <- 50
n_samples_low  <- 50

# Simulate count matrix
set.seed(123)
counts_high <- matrix(rpois(n_genes * n_samples_high, lambda = 50), n_genes, n_samples_high)
counts_low  <- matrix(rpois(n_genes * n_samples_low,  lambda = 50), n_genes, n_samples_low)

# Add differential expression for ~500 genes
de_genes <- 1:500
counts_high[de_genes, ] <- matrix(rpois(500 * n_samples_high, lambda = 150), 500, n_samples_high)

count_matrix <- cbind(counts_high, counts_low)
rownames(count_matrix) <- sprintf("GENE_%05d", 1:n_genes)
group <- factor(c(rep("HIGH_ALT", n_samples_high), rep("LOW_ALT", n_samples_low)))

dge <- DGEList(counts = count_matrix, group = group)
dge <- filterByExpr(dge)
dge <- calcNormFactors(dge)
design <- model.matrix(~group)
dge <- estimateDisp(dge, design)
fit <- glmQLFit(dge, design)
qlf <- glmQLFTest(fit, coef = 2)
results_table <- topTags(qlf, n = 50)

cat(sprintf("Differentially expressed genes (FDR < 0.05): %d\n",
            sum(decideTests(qlf) != 0)))
cat("\nTop 10 DE genes:\n")
print(results_table$table[1:10, ])

# =========================================================
# 8. SAVE RESULTS
# =========================================================
output_dir <- "results"
dir.create(output_dir, showWarnings = FALSE, recursive = TRUE)

write_csv(cohort, file.path(output_dir, "altitude_cohort.csv"))
write_csv(descriptive_stats, file.path(output_dir, "descriptive_stats.csv"))
saveRDS(ams_model, file.path(output_dir, "ams_logistic_model.rds"))
saveRDS(cox_model, file.path(output_dir, "cox_ams_model.rds"))
saveRDS(pca_result, file.path(output_dir, "pca_result.rds"))

cat("\n=== Results saved to ./results/ ===\n")
cat("Files: altitude_cohort.csv, descriptive_stats.csv, models/*.rds\n")
