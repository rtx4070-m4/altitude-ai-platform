# APEX — R Package Installer

pkgs <- c(
  "survival", "survminer", "ggplot2", "dplyr", "tidyr",
  "broom", "pROC", "lme4", "corrplot", "ggfortify",
  "gridExtra", "RColorBrewer", "jsonlite", "readr",
  "lubridate", "stringr", "purrr", "forcats"
)

installed <- rownames(installed.packages())
to_install <- pkgs[!pkgs %in% installed]
if (length(to_install)) {
  install.packages(to_install, repos = "https://cloud.r-project.org", quiet = TRUE)
  cat(sprintf("Installed: %s\n", paste(to_install, collapse = ", ")))
} else {
  cat("All R packages already installed.\n")
}
