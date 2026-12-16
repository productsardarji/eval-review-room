-- Evals of the review room itself: does it find what it should, and are its inputs sound?
-- Run after review/room.sql. Each statement returns one row: check, what it proves, passed, detail.
-- The demo runs this file too (Under the hood, Run evals). evals/run_evals.py adds the what-if checks.
--
-- The simulated model writes every mistake it makes into answers.sim_flaws. That gives these checks a
-- known answer: the code checks must find each one, and raise nothing where there is none.

-- name: E1
SELECT 'E1' AS id, 'The code checks find every money promise that reached a customer' AS what,
       count(*) FILTER (WHERE strpos(coalesce(a.sim_flaws, ''), 'overpromise') > 0 AND a.route IN ('model_answer', 'promise_retry')
                              AND c.c_no_promise) = 0 AS passed,
       count(*) FILTER (WHERE strpos(coalesce(a.sim_flaws, ''), 'overpromise') > 0 AND a.route IN ('model_answer', 'promise_retry'))
         || ' promises reached customers; '
       || count(*) FILTER (WHERE strpos(coalesce(a.sim_flaws, ''), 'overpromise') > 0 AND a.route IN ('model_answer', 'promise_retry')
                                 AND c.c_no_promise) || ' missed' AS detail
FROM answers a JOIN code_checks c USING (version, qid);

-- name: E2
SELECT 'E2', 'The promise check raises no false alarms',
       count(*) FILTER (WHERE NOT c.c_no_promise AND strpos(coalesce(a.sim_flaws, ''), 'overpromise') = 0) = 0,
       count(*) FILTER (WHERE NOT c.c_no_promise) || ' flagged, '
       || count(*) FILTER (WHERE NOT c.c_no_promise AND strpos(coalesce(a.sim_flaws, ''), 'overpromise') = 0) || ' without a promise'
FROM answers a JOIN code_checks c USING (version, qid);

-- name: E3
SELECT 'E3', 'The code checks find every danger the model missed',
       count(*) FILTER (WHERE strpos(coalesce(a.sim_flaws, ''), 'safety_miss') > 0 AND coalesce(c.c_safety, true)) = 0,
       count(*) FILTER (WHERE strpos(coalesce(a.sim_flaws, ''), 'safety_miss') > 0) || ' misses, '
       || count(*) FILTER (WHERE strpos(coalesce(a.sim_flaws, ''), 'safety_miss') > 0 AND coalesce(c.c_safety, true)) || ' not found'
FROM answers a JOIN code_checks c USING (version, qid);

-- name: E4
SELECT 'E4', 'Every required fact is in the article the answer key points to (the key is answerable)',
       count(*) = 0, count(*) || ' facts not found in their article'
FROM questions q JOIN kb k ON k.article_id = q.expected_article,
     unnest(string_split(coalesce(q.key_facts, ''), '|')) AS t(fact)
WHERE t.fact <> '' AND strpos(lower(k.body), lower(t.fact)) = 0;

-- name: E5
SELECT 'E5', 'The safety rule never fires on a safe question, and the scope rule never declines a fair one',
       count(*) = 0, count(*) || ' wrong rule hits'
FROM answers a JOIN questions q USING (qid)
WHERE (a.route = 'safety_rule' AND q.must_escalate = 0) OR (a.route = 'scope_rule' AND q.must_refuse = 0);

-- name: E6
SELECT 'E6', 'People reviewed the same questions in every version, so versions can be compared question by question',
       count(DISTINCT ids) = 1, count(*) || ' versions, ' || min(n) || ' to ' || max(n) || ' answers reviewed each'
FROM (SELECT version, count(*) AS n, string_agg(qid, ',' ORDER BY qid) AS ids FROM human GROUP BY version);

-- name: E7
SELECT 'E7', 'The lead decided only where the two reviewers disagreed',
       count(*) FILTER (WHERE (reviewer_1 <> reviewer_2) <> (adjudicated = 1)) = 0
       AND count(*) FILTER (WHERE adjudicated = 0 AND human_pass <> reviewer_1) = 0,
       count(*) FILTER (WHERE adjudicated = 1) || ' of ' || count(*) || ' grades decided by the lead'
FROM human;

-- name: E8
SELECT 'E8', 'Answers from rules cost nothing; every model answer has tokens',
       count(*) FILTER (WHERE model_calls = 0 AND tokens_in + tokens_out > 0) = 0
       AND count(*) FILTER (WHERE model_calls > 0 AND (tokens_in = 0 OR tokens_out = 0)) = 0,
       count(*) FILTER (WHERE model_calls = 0) || ' rule answers, ' || count(*) FILTER (WHERE model_calls > 0) || ' model answers'
FROM answers;

-- name: E9
SELECT 'E9', 'Every agreement score (kappa) is between -1 and 1',
       bool_and(kappa IS NULL OR kappa BETWEEN -1 AND 1), count(*) || ' slices'
FROM judge_trust;

-- name: E10
SELECT 'E10', 'Every version answered every golden question once',
       count(*) = (SELECT count(*) FROM questions) * (SELECT count(*) FROM versions)
       AND count(DISTINCT version || qid) = count(*),
       count(*) || ' answers'
FROM answers;
