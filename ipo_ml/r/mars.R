# MARS(earth 패키지) 튜닝·적합. ipo_ml/mars.py가 전처리한 데이터를 넘기고 결과를 받아 간다.
# 실행: Rscript mars.R <입력 csv> <예측 출력 csv> <선택 조합 출력 csv> <task: reg|bin|tri>
# 입력 열: job("tune|<window>|<k>" 또는 "final|<window>"), role("fit"|"eval"), row, y, 설명변수...
# 튜닝: 창(window)마다 tune 작업(시간 순서는 검증 구간 1개, 무작위 분할은 5겹)의 평균 점수로 조합을 고르고
#       final 작업의 fit 행으로 다시 적합해 eval 행을 예측한다. 점수(클수록 좋음): 회귀 -MSE, 손실 분류 AUC, 3구간 -로그손실.
# 3구간: earth는 다범주 응답을 범주별 이항 GLM(one-vs-rest)으로 적합하므로 확률을 행 합 1로 정규화한다.
# 예측 출력의 part: test(예측 대상), valid(고른 조합의 검증 예측), insample(최종 적합 자료에 대한 표본 내 예측).

suppressPackageStartupMessages(library(earth))

args <- commandArgs(trailingOnly = TRUE)
infile <- args[1]; outfile <- args[2]; paramfile <- args[3]; task <- args[4]

data <- read.csv(infile, check.names = FALSE, stringsAsFactors = FALSE)
features <- setdiff(names(data), c("job", "role", "row", "y"))
grid <- expand.grid(degree = c(1, 2, 3), nprune = c(3, 5, 10, 15, 20, 30, NA))
levels_y <- if (task == "tri") c(0, 1, 2) else c(0, 1)

fit_mars <- function(train, degree, nprune) {
  x <- train[, features, drop = FALSE]
  np <- if (is.na(nprune)) NULL else nprune
  if (task == "reg") {
    return(earth(x, train$y, degree = degree, nprune = np))
  }
  earth(x, factor(train$y, levels = levels_y), degree = degree, nprune = np, glm = list(family = binomial))
}

predict_mars <- function(model, test) {
  p <- predict(model, newdata = test[, features, drop = FALSE], type = "response")
  p <- as.matrix(p)
  if (task == "reg") return(p[, 1])
  if (task == "bin") return(cbind(1 - p[, 1], p[, 1]))
  p <- pmax(p, 1e-6)
  p / rowSums(p)
}

auc <- function(y, s) {
  n1 <- sum(y == 1); n0 <- sum(y == 0)
  if (n1 == 0 || n0 == 0) return(NA)
  (sum(rank(s)[y == 1]) - n1 * (n1 + 1) / 2) / (n1 * n0)
}

score <- function(y, p) {
  if (task == "reg") return(-mean((y - p)^2))
  if (task == "bin") return(auc(y, p[, 2]))
  q <- pmin(pmax(p[cbind(seq_along(y), y + 1)], 1e-15), 1)
  -mean(log(q))
}

jobs <- unique(data$job)
kind <- sapply(strsplit(jobs, "|", fixed = TRUE), `[`, 1)
window <- sapply(strsplit(jobs, "|", fixed = TRUE), `[`, 2)

predictions <- list(); chosen <- list()
for (w in unique(window)) {
  tune_jobs <- jobs[kind == "tune" & window == w]
  scores <- sapply(seq_len(nrow(grid)), function(g) {
    values <- sapply(tune_jobs, function(j) {
      part <- data[data$job == j, ]
      tryCatch({
        model <- suppressWarnings(fit_mars(part[part$role == "fit", ], grid$degree[g], grid$nprune[g]))
        test <- part[part$role == "eval", ]
        score(test$y, suppressWarnings(predict_mars(model, test)))
      }, error = function(e) NA)
    })
    mean(values, na.rm = TRUE)
  })
  scores[!is.finite(scores)] <- -Inf
  best <- which.max(scores)
  as_frame <- function(rows, p, kind) {
    frame <- data.frame(window = w, part = kind, row = rows)
    if (task == "reg") frame$prediction <- p else for (k in seq_len(ncol(p))) frame[[paste0("p", k - 1)]] <- p[, k]
    frame
  }
  # 고른 조합의 검증 예측(손실 판정 기준값용): 시간 순서는 검증 구간, 무작위 분할은 5겹 표본 외 예측
  for (j in tune_jobs) {
    tune <- data[data$job == j, ]
    model <- suppressWarnings(fit_mars(tune[tune$role == "fit", ], grid$degree[best], grid$nprune[best]))
    held <- tune[tune$role == "eval", ]
    predictions[[paste(w, j)]] <- as_frame(held$row, suppressWarnings(predict_mars(model, held)), "valid")
  }
  part <- data[data$job == paste0("final|", w), ]
  fit_rows <- part[part$role == "fit", ]
  model <- suppressWarnings(fit_mars(fit_rows, grid$degree[best], grid$nprune[best]))
  test <- part[part$role == "eval", ]
  predictions[[paste(w, "test")]] <- as_frame(test$row, suppressWarnings(predict_mars(model, test)), "test")
  predictions[[paste(w, "insample")]] <- as_frame(fit_rows$row, suppressWarnings(predict_mars(model, fit_rows)), "insample")
  chosen[[w]] <- data.frame(window = w, degree = grid$degree[best], nprune = grid$nprune[best],
                            n_terms = length(model$selected.terms), score = scores[best])
}

write.csv(do.call(rbind, predictions), outfile, row.names = FALSE)
write.csv(do.call(rbind, chosen), paramfile, row.names = FALSE)
