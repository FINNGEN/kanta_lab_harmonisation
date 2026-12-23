# Status of the Kanta pairs at each step from DF13 to DF14.0.
#
# Reads the step 5 table (evaluatedHarmonisedKantaAgregatedTable.tsv) at the commit of each step with `git show`,
# and writes, next to this script:
#   - statusBySnapshot.tsv: pairs and records by mapping_status class at each step;
#   - statusByVolume.tsv: pairs by records stratum and status class (the classes of the dashboard) at each step;
#   - statusByVolume.png: the plot of statusByVolume.tsv, one group of bars per stratum (over 50 records), one bar per step.
#
# Run from the root of the repository: Rscript DOCUMENTATION/DF14.0/plotStatusBySnapshot.R

# ---- Settings ----
outDir <- "DOCUMENTATION/DF14.0"
evaluatedPath <- "DATA/5_EvaluateHarmonisedData/evaluatedHarmonisedKantaAgregatedTable.tsv"

snapshots <- tibble::tribble(
  ~step, ~label, ~commit,
  "0", "DF13 (by hand)", "66c7b4b",
  "1", "1. LLM mapping workflow", "aa023ae",
  "2a", "2a. Agent vs agent", "72cade0",
  "2b", "2b. Agent vs human", "72b856e",
  "2c", "2c. Error patterns", "6e3a1e7",
  "3", "3. Autonomous agentic loop (DF14.0)", "3a5f35f"
)

# The strata and classes of "Status per volume" in the dashboard (SCRIPTS/7_BuildDashboard/scripts/buildDashboard.R)
volumeStrata <- tibble::tribble(
  ~stratum, ~from, ~to,
  "More than 5k", 5000, Inf,
  "5k to 1k", 1000, 5000,
  "1k to 500", 500, 1000,
  "500 to 250", 250, 500,
  "250 to 100", 100, 250,
  "100 to 50", 50, 100,
  "50 to 25", 25, 50,
  "25 or fewer", -Inf, 25
)
volumeClasses <- tibble::tribble(
  ~class, ~color,
  "Mapped, AGREE", "#2f8f46",
  "Mapped, no values to compare", "#d4f1d4",
  "Mapped, WARNING", "#fdf3c4",
  "ERROR, DISAGREE or values with missing units", "#f9d3d3",
  "Undecided", "#8e6bbf",
  "Ignored", "#8b929c",
  "Not mapped or missing", "#e5e7eb"
)

# ---- Read ----
readSnapshot <- function(commit) {
  text <- system2("git", c("show", paste0(commit, ":", evaluatedPath)), stdout = TRUE)
  table <- readr::read_tsv(I(paste(text, collapse = "\n")), col_types = readr::cols(.default = "c"), na = "")
  dplyr::transmute(table,
    mapping_status, harmonisation_values_status = dplyr::coalesce(harmonisation_values_status, ""),
    n = as.numeric(n)
  )
}
evaluated <- dplyr::bind_rows(lapply(seq_len(nrow(snapshots)), function(i) {
  dplyr::mutate(readSnapshot(snapshots$commit[i]), step = snapshots$step[i])
}))
evaluated <- dplyr::left_join(evaluated, snapshots, by = "step")

# ---- Classify ----
evaluated <- dplyr::mutate(evaluated,
  status = dplyr::if_else(startsWith(mapping_status, "ERROR"), "ERROR", mapping_status),
  class = dplyr::case_when(
    startsWith(mapping_status, "ERROR") |
      harmonisation_values_status %in% c("DISAGREE", "Error: values with missing units") ~ volumeClasses$class[4],
    mapping_status == "MAPPED" & harmonisation_values_status == "AGREE" ~ volumeClasses$class[1],
    mapping_status == "MAPPED" & harmonisation_values_status == "WARNING" ~ volumeClasses$class[3],
    mapping_status == "MAPPED" ~ volumeClasses$class[2],
    mapping_status == "UNDECIDED" ~ volumeClasses$class[5],
    mapping_status == "IGNORE" ~ volumeClasses$class[6],
    TRUE ~ volumeClasses$class[7]
  )
)
# A pair is in the stratum whose (from, to] holds its n, as in the dashboard
evaluated$stratum <- vapply(evaluated$n, function(x) volumeStrata$stratum[x > volumeStrata$from & x <= volumeStrata$to][1], "")

# ---- Summarise ----
statusOrder <- c("MAPPED", "UNDECIDED", "IGNORE", "ERROR", "NOT-MAPPED", "MISSING")
bySnapshot <- evaluated |>
  dplyr::count(step, label, commit, status, name = "pairs") |>
  dplyr::left_join(dplyr::summarise(dplyr::group_by(evaluated, step, status), records = sum(n), .groups = "drop"),
    by = c("step", "status")) |>
  dplyr::mutate(status = factor(status, statusOrder)) |>
  dplyr::arrange(step, status)
readr::write_tsv(bySnapshot, file.path(outDir, "statusBySnapshot.tsv"), na = "")

byVolume <- evaluated |>
  dplyr::count(step, label, stratum, class, name = "pairs") |>
  tidyr::complete(tidyr::nesting(step, label), stratum, class, fill = list(pairs = 0)) |>
  dplyr::mutate(
    stratum = factor(stratum, volumeStrata$stratum),
    class = factor(class, rev(volumeClasses$class)),
    label = factor(label, snapshots$label)
  ) |>
  dplyr::arrange(stratum, label, class)
readr::write_tsv(byVolume, file.path(outDir, "statusByVolume.tsv"), na = "")

# ---- Plot ----
# The strata of 50 records or fewer are left out of the plot (still in statusByVolume.tsv): out of scope and unchanged
plotStrata <- setdiff(volumeStrata$stratum, c("50 to 25", "25 or fewer"))
plot <- ggplot2::ggplot(dplyr::filter(byVolume, stratum %in% plotStrata), ggplot2::aes(x = label, y = pairs, fill = class)) +
  ggplot2::geom_col(width = 0.85, colour = "white", linewidth = 0.1) +
  ggplot2::facet_wrap(~stratum, drop = TRUE, nrow = 1, strip.position = "bottom", scales = "fixed") +
  ggplot2::scale_fill_manual(values = setNames(volumeClasses$color, volumeClasses$class),
    breaks = volumeClasses$class, name = NULL) +
  ggplot2::scale_x_discrete(labels = snapshots$step) +
  ggplot2::scale_y_continuous(labels = scales::label_comma(), expand = ggplot2::expansion(mult = c(0, 0.02))) +
  ggplot2::labs(
    x = "Records per pair (bars within a group: 0 DF13, 1 LLM workflow, 2a-2c human-in-the-loop, 3 autonomous loop)",
    y = "Number of pairs"
  ) +
  ggplot2::theme_minimal(base_size = 11) +
  ggplot2::theme(
    panel.grid.major.x = ggplot2::element_blank(),
    strip.placement = "outside",
    strip.text = ggplot2::element_text(face = "bold"),
    panel.spacing.x = grid::unit(0.6, "lines"),
    legend.position = "bottom",
    plot.background = ggplot2::element_rect(fill = "white", colour = NA)
  ) +
  ggplot2::guides(fill = ggplot2::guide_legend(nrow = 2))
ggplot2::ggsave(file.path(outDir, "statusByVolume.png"), plot, width = 11, height = 6, dpi = 150)
message("Wrote ", file.path(outDir, c("statusBySnapshot.tsv", "statusByVolume.tsv", "statusByVolume.png")))
