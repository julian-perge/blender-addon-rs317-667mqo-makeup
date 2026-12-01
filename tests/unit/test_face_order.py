import pytest

from rsps_toolkit.formats import Model
from rsps_toolkit.formats.face_order import paint_levels, visible_faces


def model(faces, priorities):
    n = len(faces)
    return Model(
        vertices=[(0, 0, 0), (10, 0, 0), (0, 10, 0), (0, 0, 10)],
        faces=faces,
        face_colours=[1] * n,
        face_textures=[None] * n,
        render_priorities=priorities,
        face_alphas=[0] * n,
        face_texture_triangles=[None] * n,
        flat_shaded=[False] * n,
    )


def test_the_later_of_two_equal_priority_stacked_faces_stays():
    assert visible_faces(model([(0, 1, 2), (0, 1, 2)], [3, 3])) == [1]


def test_a_higher_priority_beats_a_later_face():
    assert visible_faces(model([(0, 1, 2), (0, 1, 2)], [5, 3])) == [0]


def test_rotated_corner_order_is_the_same_face():
    assert visible_faces(model([(0, 1, 2), (1, 2, 0)], [1, 1])) == [1]


def test_opposite_winding_is_a_different_face():
    assert visible_faces(model([(0, 1, 2), (0, 2, 1)], [1, 1])) == [0, 1]


def test_distinct_faces_all_stay():
    assert visible_faces(model([(0, 1, 2), (0, 1, 3)], [1, 1])) == [0, 1]


# The expected levels below come from docs/research/render-priority.md, "Draw order inside one model", steps 4 to 7:
# priorities 0 to 9 in rising order, and the faces of 10 and 11 painted before priority 0, 3 or 5 when they are farther
# than the mean of the front faces of 1 and 2, 3 and 4, or 6 and 8, else after priority 9. The 18 levels in order are
# 10 and 11 at stage 0, 0, 1, 2, 10 and 11 at stage 1, 3, 4, 10 and 11 at stage 2, 5 to 9, 10 and 11 at stage 3.


def levels(faces, front=None):
    priorities = [p for p, _ in faces]
    depths = [d for _, d in faces]
    return paint_levels(priorities, depths, [True] * len(faces) if front is None else front)


def test_priorities_0_to_9_are_painted_in_rising_order_whatever_their_depth():
    assert levels([(p, 100.0 - p) for p in range(10)]) == [2, 3, 4, 7, 8, 11, 12, 13, 14, 15]


def test_a_priority_10_face_farther_than_the_mean_of_1_and_2_is_painted_before_priority_0():
    # The mean of the front faces of 1 and 2 is 50, and the 10 face at 51 is farther.
    assert levels([(1, 40.0), (2, 60.0), (10, 51.0)])[2] == 0


def test_a_priority_10_face_nearer_than_the_mean_of_1_and_2_waits_for_the_mean_of_3_and_4():
    # Mean of 1 and 2: 50. Mean of 3 and 4: 30. The face at 40 is painted before priority 3.
    assert levels([(1, 40.0), (2, 60.0), (3, 20.0), (4, 40.0), (10, 40.0)])[4] == 5


def test_a_priority_10_face_that_passes_only_the_mean_of_6_and_8_is_painted_before_priority_5():
    faces = [(1, 50.0), (3, 50.0), (6, 10.0), (8, 20.0), (10, 30.0)]
    assert levels(faces)[4] == 9


def test_a_priority_10_face_nearer_than_every_mean_is_painted_after_priority_9():
    faces = [(1, 50.0), (3, 50.0), (6, 50.0), (10, 30.0)]
    assert levels(faces)[3] == 16


def test_a_face_at_the_mean_depth_is_not_farther_than_it():
    # The client tests "greater than" (ej.ae offsets 1370 to 1523).
    assert levels([(1, 50.0), (10, 50.0)])[1] == 5


def test_a_group_with_no_front_face_holds_back_no_face():
    # The client's mean is 0 for an empty group, and every bucket number is above 0.
    assert levels([(10, 5.0)]) == [0]
    assert levels([(3, 50.0), (10, 5.0)]) == [7, 0]


def test_back_faces_are_left_out_of_the_means():
    # Only front faces are bucketed (step 1), so the back face of priority 1 at 0 does not pull the mean down to 25.
    faces = [(1, 50.0), (1, 0.0), (10, 30.0)]
    assert levels(faces, front=[True, False, True])[2] == 5
    assert levels(faces)[2] == 0


def test_a_priority_11_face_comes_one_level_after_a_priority_10_face_of_its_stage():
    assert levels([(10, 60.0), (11, 60.0)]) == [0, 1]


def test_a_priority_11_face_is_never_painted_before_the_last_priority_10_face():
    # Step 7: the 10 list is used up first. The nearest 10 face, at 30, is nearer than every mean and waits until after
    # priority 9, so the 11 face at 80, which alone would go before priority 0, waits with it.
    faces = [(1, 50.0), (3, 40.0), (6, 35.0), (10, 30.0), (10, 90.0), (11, 80.0)]
    assert levels(faces) == [3, 7, 12, 16, 0, 17]


def test_a_priority_11_face_waits_for_the_nearest_front_10_face_only():
    # The back 10 face at 30 is never bucketed, so it does not hold back the 11 face.
    faces = [(1, 50.0), (10, 30.0), (11, 80.0)]
    assert levels(faces, front=[True, False, True])[2] == 1


def test_a_priority_above_11_and_inputs_of_other_lengths_are_refused():
    with pytest.raises(ValueError, match="12 is not 0 to 11"):
        paint_levels([12], [1.0], [True])
    with pytest.raises(ValueError, match="one priority, one depth and one front"):
        paint_levels([1, 2], [1.0], [True])
