import math

# Each record: current marks, attendance, study hours per day,
# assignment score, previous test marks, final marks
HISTORY = [
    [85, 92, 5, 88, 82, 87],
    [72, 80, 3, 70, 68, 71],
    [55, 65, 2, 60, 50, 54],
    [92, 96, 6, 95, 90, 94],
    [40, 55, 1, 45, 38, 42],
    [68, 75, 3, 72, 65, 69],
    [78, 85, 4, 80, 75, 79],
    [60, 70, 2, 58, 62, 61],
    [88, 90, 5, 85, 86, 88],
    [35, 50, 1, 40, 30, 36],
    [74, 82, 4, 76, 70, 75],
    [82, 88, 4, 84, 80, 83],
    [50, 60, 2, 52, 48, 51],
    [95, 98, 7, 96, 93, 96],
    [66, 72, 3, 64, 60, 65],
    [58, 68, 2, 62, 55, 59],
    [90, 94, 6, 91, 88, 91],
    [45, 58, 2, 50, 42, 47],
    [70, 78, 3, 74, 72, 72],
    [80, 86, 4, 78, 77, 80],
    [62, 74, 3, 66, 58, 63],
    [76, 84, 5, 82, 73, 78],
    [52, 62, 1, 55, 49, 53],
    [86, 91, 5, 89, 84, 87],
    [64, 70, 2, 60, 63, 64],
]

# weights for the composite score used by linear regression
WEIGHTS = [0.35, 0.20, 0.15, 0.15, 0.15]


def scale_inputs(values):
    # bring every input to a 0-100 scale (study hours are out of 24)
    return [values[0], values[1], values[2] / 24 * 100, values[3], values[4]]


def euclidean_distance(a, b):
    total = 0
    for i in range(len(a)):
        diff = a[i] - b[i]
        total = total + diff * diff
    return math.sqrt(total)


def limit_marks(value):
    if value > 100:
        value = 100
    if value < 0:
        value = 0
    return round(value, 1)


def knn_predict(values, k=5):
    new_point = scale_inputs(values)

    # distance to every record, stored as [distance, final marks]
    distances = []
    for record in HISTORY:
        old_point = scale_inputs(record[0:5])
        distance = euclidean_distance(new_point, old_point)
        distances.append([distance, record[5]])

    # selection sort, smallest distance first
    count = len(distances)
    for i in range(count):
        smallest = i
        for j in range(i + 1, count):
            if distances[j][0] < distances[smallest][0]:
                smallest = j
        temp = distances[i]
        distances[i] = distances[smallest]
        distances[smallest] = temp

    # average the final marks of the k nearest records
    total = 0
    for i in range(k):
        total = total + distances[i][1]
    return limit_marks(total / k)


def composite_score(scaled):
    score = 0
    for i in range(len(scaled)):
        score = score + scaled[i] * WEIGHTS[i]
    return score


def linear_regression_predict(values):
    xs = []
    ys = []
    for record in HISTORY:
        xs.append(composite_score(scale_inputs(record[0:5])))
        ys.append(record[5])

    total_x = 0
    total_y = 0
    for i in range(len(xs)):
        total_x = total_x + xs[i]
        total_y = total_y + ys[i]
    mean_x = total_x / len(xs)
    mean_y = total_y / len(ys)

    top = 0
    bottom = 0
    for i in range(len(xs)):
        dx = xs[i] - mean_x
        dy = ys[i] - mean_y
        top = top + dx * dy
        bottom = bottom + dx * dx
    slope = top / bottom
    intercept = mean_y - slope * mean_x

    x = composite_score(scale_inputs(values))
    y = slope * x + intercept
    return {
        "prediction": limit_marks(y),
        "score": round(x, 2),
        "slope": round(slope, 3),
        "intercept": round(intercept, 2),
    }


def performance_level(marks):
    if marks >= 90:
        return "Excellent"
    if marks >= 75:
        return "Good"
    if marks >= 60:
        return "Average"
    return "Needs Improvement"


def level_class(level):
    if level == "Excellent":
        return "excellent"
    if level == "Good":
        return "good"
    if level == "Average":
        return "average"
    return "low"


def get_recommendation(level, values):
    if level == "Excellent":
        text = "You are on a strong track. Keep your routine and spend extra time on tricky topics."
    elif level == "Good":
        text = "Good work. A little more revision and past papers can move you into the top band."
    elif level == "Average":
        text = "You can improve with a fixed daily study slot and regular revision of weak chapters."
    else:
        text = "Start with the basics of each chapter and study every day. Ask teachers about topics you find hard."

    # extra hints from the weak inputs
    if values[1] < 75:
        text = text + " Attendance is below 75%, so try not to miss classes."
    if values[2] < 3:
        text = text + " Aim for at least 3 hours of focused study each day."
    if values[3] < 60:
        text = text + " Put more effort into assignments."
    return text
