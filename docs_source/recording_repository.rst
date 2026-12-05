Репозиторий записей на заезд
===========================

``RecordingRepository`` сохраняет заезд и связь ``RunCart`` в одной
транзакции. При отмене он обновляет ``is_cancelled`` и удаляет связанные
записи ``RunCart``.

.. automodule:: app.repositories.recording_repository
   :members:
   :member-order: bysource
