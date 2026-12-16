import pytest

from char_sample import sample


@pytest.fixture
def seq():
    return sample()
