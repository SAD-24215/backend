class LoginAlreadyExistsError(Exception):
    pass


class ClassicCredentialsAlreadySetError(Exception):
    pass


class CartModelNotFoundError(Exception):
    pass


class CartInUseError(Exception):
    pass


class CartModelInUseError(Exception):
    pass


class InvalidMarshallError(Exception):
    """Указанный пользователь не является маршалом."""


class DayAlreadyExistsError(Exception):
    """У этого маршала уже есть рабочий день на указанную дату."""


class DayInUseError(Exception):
    """День связан с другими записями и не может быть удалён."""


class DayNotFoundError(Exception):
    """Рабочий день с указанным ID отсутствует."""


class HourAlreadyExistsError(Exception):
    """На рабочий день уже добавлен интервал с таким временем."""


class HourInUseError(Exception):
    """На интервал ссылаются другие записи."""


class RecordingConflictError(Exception):
    """Выбранный карт недоступен для записи на заезд."""
