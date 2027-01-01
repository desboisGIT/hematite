"""Twelve short programs in NumPy. programs.blood has the same ones for Hematite, in the same order."""

import numpy as np


def spectrogram(signal):
    """Loudness of each frequency over time, in decibels, from half-overlapping windows."""
    width = 256
    frames = np.lib.stride_tricks.sliding_window_view(signal, width)[:: width // 2]
    window = np.hanning(width)
    spectrum = np.fft.rfft(frames * window, axis=1)
    power = np.abs(spectrum) ** 2 / (window @ window)
    return 10 * np.log10(power + 1e-12)


def resample(time, signal, grid):
    """Smooth readings taken at irregular times and read them on a regular grid."""
    width = 21
    smooth = np.convolve(signal, np.ones(width) / width, mode="valid")
    half = width // 2
    return np.interp(grid, time[half:-half], smooth)


def components(x):
    """Fill missing cells with the mean of their column and rebuild the table from three principal components."""
    mean = np.nanmean(x, axis=0)
    centered = np.where(np.isnan(x), mean, x) - mean
    covariance = centered.T @ centered / (len(x) - 1)
    _, vectors = np.linalg.eigh(covariance)
    basis = vectors[:, -3:]
    return centered @ basis @ basis.T + mean


def logistic(x, y):
    """Fit a logistic regression with gradient descent and return the probabilities."""
    w = np.zeros(x.shape[1])
    bias = 0.0
    for _ in range(60):
        residual = 1 / (1 + np.exp(-(x @ w + bias))) - y
        slope = x.T @ residual / len(x) + 0.01 * w
        w -= 0.4 * slope
        bias -= 0.4 * residual.mean()
    return 1 / (1 + np.exp(-(x @ w + bias)))


def eliminate(system):
    """Solve linear equations by Gauss-Jordan elimination. The last column holds the right side."""
    a = system.copy()
    for k in range(len(a)):
        pivot = k + np.abs(a[k:, k]).argmax()
        a[[k, pivot]] = a[[pivot, k]]
        a[k] /= a[k, k]
        active = a[:, k] != 0
        active[k] = False
        a[active] -= a[active, k, None] * a[k]
    return a[:, -1].copy()


def ratings(table, observed, users, items):
    """Describe users and items with a few numbers each, from the observed ratings, and predict all ratings."""
    mean = (table * observed).sum() / observed.sum()
    u, v = users.copy(), items.copy()
    for _ in range(35):
        residual = (u @ v.T + mean - table) * observed
        du = residual @ v + 0.1 * u
        dv = residual.T @ u + 0.1 * v
        u -= 0.01 * du
        v -= 0.01 * dv
    return u @ v.T + mean


def options(z, strikes):
    """Price call options with random final prices. The second row holds the standard errors."""
    rate, volatility = 0.04, 0.2
    final = 100 * np.exp(rate - volatility**2 / 2 + volatility * z)
    gain = np.exp(-rate) * np.maximum(final[:, None] - strikes, 0)
    return np.stack([gain.mean(axis=0), gain.std(axis=0, ddof=1) / np.sqrt(len(z))])


def edges(x):
    """Blur an image and measure how quickly it changes at each pixel."""
    h = (x[:, :-2] + 2 * x[:, 1:-1] + x[:, 2:]) / 4
    blur = (h[:-2] + 2 * h[1:-1] + h[2:]) / 4
    dx = blur[1:-1, 2:] - blur[1:-1, :-2]
    dy = blur[2:, 1:-1] - blur[:-2, 1:-1]
    return np.hypot(dx, dy) / 2


def nearest(queries, points, labels):
    """The label of the nearest point to each query, and the distance to it."""
    q2 = (queries * queries).sum(axis=1, keepdims=True)
    p2 = (points * points).sum(axis=1)
    distance = q2 + p2 - 2 * (queries @ points.T)
    found = distance.argmin(axis=1)
    best = distance[np.arange(len(queries)), found]
    return np.column_stack([labels[found], np.sqrt(np.maximum(best, 0))])


def clusters(x, seeds):
    """Twelve rounds of k-means. An empty cluster keeps its center."""
    centers = seeds.copy()
    for _ in range(12):
        delta = x[:, None, :] - centers
        labels = (delta * delta).sum(axis=2).argmin(axis=1)
        for j in range(len(centers)):
            members = x[labels == j]
            if len(members):
                centers[j] = members.mean(axis=0)
    return centers


def chain(counts, start):
    """The long-run shares of the states of a Markov chain, from counted transitions."""
    transition = counts / counts.sum(axis=1, keepdims=True)
    p = start / start.sum()
    for _ in range(200):
        updated = p @ transition
        change = np.max(np.abs(updated - p))
        p = updated
        if change < 1e-13:
            break
    return p


def kalman(z):
    """Follow a random walk through noisy readings. Returns each estimate and its uncertainty."""
    estimate, variance = 0.0, 1.0
    history = []
    for reading in z:
        variance += 0.01
        gain = variance / (variance + 0.25)
        estimate += gain * (reading - estimate)
        variance *= 1 - gain
        history.append((estimate, np.sqrt(variance)))
    return np.array(history)


PROGRAMS = [spectrogram, resample, components, logistic, eliminate, ratings, options, edges, nearest, clusters, chain, kalman]
