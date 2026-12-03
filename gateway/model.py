"""One-class k-nearest-neighbour novelty detector. Standard library only."""
import math
import statistics

def vector(temp, humidity, model):
    return [(temp-model["mean"][0])/model["scale"][0],
            (humidity-model["mean"][1])/model["scale"][1]]

def distance_score(temp, humidity, model):
    x, y = vector(temp,humidity,model)
    distances = sorted((x-a)**2 + (y-b)**2 for a,b in model["centres"])
    return math.sqrt(distances[model["k"]-1])

def train(rows, origin):
    if len(rows) < 40:
        raise ValueError("at least 40 normal observations")
    # Last fifth is never used as neighbours. Preserve the order of the capture.
    cut = len(rows)*4//5
    training, calibration = rows[:cut], rows[cut:]
    model = {"algorithm":"one-class kNN", "k":5, "features":["temperature","humidity"],
             "source":origin, "trainingRows":cut, "calibrationRows":len(calibration),
             "mean":[statistics.mean(vals) for vals in zip(*training)],
             "scale":[max(0.1,statistics.stdev(vals)) for vals in zip(*training)]}
    model["centres"] = [vector(t,h,model) for t,h in training]
    scores = sorted(distance_score(t,h,model) for t,h in calibration)
    model["threshold"] = max(.05,scores[math.ceil(.975*len(scores))-1])
    return model

def detect(state, model):
    t, h = state.get("temperature"), state.get("humidity")
    if t is None or h is None:
        return {}
    score = distance_score(t,h,model)
    return {"aiScore":round(score,4), "aiAnomaly":score>model["threshold"]}
