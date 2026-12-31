import numpy as np

from vision.features import HOG, RawPixels, gradients


def test_raw_flattens():
    X = np.random.default_rng(0).random((5, 8, 8))
    assert RawPixels().transform(X).shape == (5, 64)


def test_gradients_of_horizontal_ramp():
    img = np.tile(np.arange(8, dtype=float), (8, 1))
    gx, gy = gradients(img)
    assert np.allclose(gx[2:-2, 2:-2], 2.0)  # central difference of slope 1
    assert np.allclose(gy[2:-2, 2:-2], 0.0)


def test_hog_shape_and_unit_norm():
    X = np.random.default_rng(1).random((4, 8, 8))
    F = HOG(cell=4, bins=8).transform(X)
    assert F.shape == (4, 4 * 8)
    assert np.allclose(np.linalg.norm(F, axis=1), 1.0, atol=1e-3)


def test_hog_peaks_in_expected_orientation_bin():
    img = np.tile(np.arange(8, dtype=float), (8, 1))  # gradient points along +x => 0 degrees
    f = HOG(cell=4, bins=8).transform(img[None])[0].reshape(4, 8)
    assert (f.argmax(axis=1) == 0).all()


def test_hog_blank_image_is_finite():
    F = HOG().transform(np.zeros((1, 8, 8)))
    assert np.isfinite(F).all() and np.allclose(F, 0)
