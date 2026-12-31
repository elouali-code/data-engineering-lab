import numpy as np

from vision import augment


def imgs():
    return np.arange(2 * 4 * 4, dtype=float).reshape(2, 4, 4) / 32 + 0.1


def test_shift_moves_pixels_and_zero_fills():
    X = imgs()
    S = augment.shift(X, 1, 0)
    assert np.array_equal(S[:, :, 1:], X[:, :, :-1])
    assert (S[:, :, 0] == 0).all()


def test_shift_negative_and_roundtrip_loses_only_border():
    X = imgs()
    back = augment.shift(augment.shift(X, 1, 1), -1, -1)
    assert np.array_equal(back[:, :-1, :-1], X[:, :-1, :-1])


def test_shift_larger_than_image_is_blank():
    assert augment.shift(imgs(), 9, 0).sum() == 0


def test_noise_is_seeded_and_clipped():
    X = imgs()
    a, b = augment.gaussian_noise(X, 0.5, 3), augment.gaussian_noise(X, 0.5, 3)
    assert np.array_equal(a, b)
    assert a.min() >= 0 and a.max() <= 1


def test_occlude_zeroes_a_square_per_image():
    X = np.ones((3, 8, 8))
    O = augment.occlude(X, 3, seed=1)
    assert all((o == 0).sum() == 9 for o in O)
    assert (X == 1).all()  # input untouched


def test_augment_training_set_sizes_and_labels():
    X, y = imgs(), np.array([0, 1])
    Xa, ya = augment.augment_training_set(X, y)
    assert len(Xa) == len(ya) == 12
    assert list(ya[:2]) == [0, 1] and list(ya[2:4]) == [0, 1]
