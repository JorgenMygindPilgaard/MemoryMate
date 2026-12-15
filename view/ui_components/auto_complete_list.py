import os
import re

from PyQt6.QtCore import Qt, QEvent, QModelIndex, QStringListModel, QTimer
from PyQt6.QtWidgets import QCompleter


class AutoCompleteList(QCompleter):
    get_instance_active = False
    instance_index = {}

    _WORD_RE = re.compile(r'[^\W_]*')   # a run of letters/digits (possibly empty)
    _FIRST_WORD_RE = re.compile(r'[^\W_]+')

    def __init__(self, list_name):
        if not AutoCompleteList.get_instance_active:
            raise Exception('Please use getInstance method')
        super().__init__()
        self.list_name = list_name
        self.file_name = ""
        self.list = []
        self.scores = {}          # item -> {word (lowercase): score}
        self.current_score = 0
        self._last_prefix = ""    # what the user typed at the latest search
        self.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

        # We do the filtering and sorting ourselves, so Qt must not filter again
        self.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self._model = QStringListModel()
        self.setModel(self._model)

        # Let the popup's view notify us of key presses
        self.popup().installEventFilter(self)

        # Fires when the user picks an entry from the popup
        self.activated[str].connect(self.registerChoice)

    @staticmethod
    def getInstance(list_name):
        auto_complete_list = AutoCompleteList.instance_index.get(list_name)
        if auto_complete_list is None:
            AutoCompleteList.get_instance_active = True
            auto_complete_list = AutoCompleteList(list_name)
            AutoCompleteList.get_instance_active = False
            AutoCompleteList.instance_index[list_name] = auto_complete_list
        return auto_complete_list

    # ---------- matching and sorting ----------

    def splitPath(self, path):
        # Qt calls this every time the typed text changes, so it is our hook
        # for rebuilding the list of matches.
        self._last_prefix = path
        self._refreshModel(path)
        return [path]

    def _scrollPopupToTop(self):
        popup = self.popup()
        if popup.isVisible() and popup.model() is not None:
            popup.setCurrentIndex(QModelIndex())  # clear any stale highlight
            popup.scrollToTop()

    def _refreshModel(self, prefix=None):
        if prefix is None:
            prefix = self.completionPrefix()
        prefix = prefix.lower()

        if prefix:
            matches = [item for item in self.list if self._matchedWords(item, prefix)]
        else:
            matches = list(self.list)

        # Score only counts for the word(s) the prefix actually matches
        matches.sort(key=lambda item: (-self._itemScore(item, prefix), item.lower()))
        self._model.setStringList(matches)
        # Scroll after Qt has finished updating the popup
        QTimer.singleShot(0, self._scrollPopupToTop)

    @classmethod
    def _matchedWords(cls, item, prefix):
        """Return the words (lowercase) in item whose start matches prefix."""
        low = item.lower()
        words = []
        pos = low.find(prefix)
        while pos != -1:
            if pos == 0 or not low[pos - 1].isalnum():
                word = cls._WORD_RE.match(low, pos).group()
                if word:
                    words.append(word)
            pos = low.find(prefix, pos + 1)
        return words

    @classmethod
    def _firstWord(cls, item):
        low = item.lower()
        m = cls._FIRST_WORD_RE.search(low)
        return m.group() if m else low

    def _itemScore(self, item, prefix):
        word_scores = self.scores.get(item)
        if not word_scores:
            return 0
        if not prefix:
            return max(word_scores.values())
        return max((word_scores.get(w, 0) for w in self._matchedWords(item, prefix)),
                   default=0)

    def _giveScore(self, item, word, score):
        self.scores.setdefault(item, {})[word] = score

    def registerChoice(self, item):
        """Give the word that matched the typed text one point."""
        if item in self.list:
            prefix = self._last_prefix.lower()
            words = self._matchedWords(item, prefix) if prefix else []
            word = words[0] if words else self._firstWord(item)
            self.current_score += 1
            self._giveScore(item, word, self.current_score)

    # ---------- popup key handling ----------

    def eventFilter(self, obj, event):
        # obj is the popup's QListView
        if obj is self.popup() and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
                index = self.popup().currentIndex()
                if index.isValid():
                    item = index.data()
                    # Defer the removal until Qt has finished handling the key
                    QTimer.singleShot(0, lambda it=item: self.removeItem(it))
                    return True  # swallow the key so it doesn't do anything else
        return super().eventFilter(obj, event)

    # ---------- list management ----------

    def removeItem(self, item):
        if item in self.list:
            self.list.remove(item)
            self.scores.pop(item, None)
            self._refreshModel()
            if self.file_name:
                self.__saveFile()

    def collectItem(self, list_item):
        if list_item not in self.list:
            self.list.append(list_item)
            self.current_score += 1
            self._giveScore(list_item, self._firstWord(list_item), self.current_score)
            self._refreshModel()
            if self.file_name != "":
                self.__appendFile([list_item])

    def collectItems(self, list_items=[]):
        appended_list_items = []
        for list_item in list_items:
            if list_item not in self.list:
                self.list.append(list_item)
                appended_list_items.append(list_item)
                word = self._firstWord(list_item)
                old = self.scores.get(list_item, {}).get(word, 0)
                self._giveScore(list_item, word, old + 1)

        if appended_list_items != []:
            self._refreshModel()
            if self.file_name != "":
                self.__appendFile(appended_list_items)

    # ---------- files ----------

    def setFileName(self, file_name):
        if file_name != self.file_name:
            self.file_name = file_name
            self.__prepareFile()

    def __prepareFile(self):
        if os.path.isfile(self.file_name):
            list_in_memory = self.list
            self.list = self.__loadFromFile()
            self.collectItems(list_in_memory)
        else:
            with open(self.file_name, "w") as outfile:
                for list_item in self.list:
                    outfile.write(list_item + '\n')
        self._refreshModel()

    def __appendFile(self, list_items):
        with open(self.file_name, 'a') as outfile:
            for list_item in list_items:
                outfile.write(list_item + '\n')

    def __saveFile(self):
        # Full rewrite needed since removal can't just append
        with open(self.file_name, "w") as outfile:
            for list_item in self.list:
                outfile.write(list_item + '\n')

    def __loadFromFile(self):
        result = []
        with open(self.file_name, 'r') as infile:
            for list_item in infile:
                result.append(list_item.strip())
        return result


# import os
# import re
# from PyQt6.QtCore import Qt, QStringListModel, QEvent, QTimer, QModelIndex
# from PyQt6.QtWidgets import QCompleter
#
#
# class AutoCompleteList(QCompleter):
#     get_instance_active = False
#     instance_index = {}
#
#     def __init__(self, list_name):
#         if not AutoCompleteList.get_instance_active:
#             raise Exception('Please use getInstance method')
#         super().__init__()
#         self.list_name = list_name
#         self.file_name = ""
#         self.list = []
#         self.scores = {}  # item -> {word (lowercase): score}
#         self.current_score = 0
#         self._last_prefix = ""  # what the user typed at the latest search
#         self.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
#
#         # We do the filtering and sorting ourselves, so Qt must not filter again
#         self.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
#         self._model = QStringListModel()
#         self.setModel(self._model)
#
#         # Let the popup's view notify us of key presses
#         self.popup().installEventFilter(self)
#
#         # # Fires when the user picks an entry from the popup
#         self.activated[str].connect(self.registerChoice)
#
#     @staticmethod
#     def getInstance(list_name):
#         auto_complete_list = AutoCompleteList.instance_index.get(list_name)
#         if auto_complete_list is None:
#             AutoCompleteList.get_instance_active = True
#             auto_complete_list = AutoCompleteList(list_name)
#             AutoCompleteList.get_instance_active = False
#             AutoCompleteList.instance_index[list_name] = auto_complete_list
#         return auto_complete_list
#
#     # ---------- matching and sorting ----------
#
#     def splitPath(self, path):
#         # Qt calls this every time the typed text changes, so it is our hook
#         # for rebuilding the list of matches.
#         self._refreshModel(path)
#         return [path]
#
#     def _scrollPopupToTop(self):
#         popup = self.popup()
#         if popup.isVisible() and popup.model() is not None:
#             popup.setCurrentIndex(QModelIndex())  # clear any stale highlight
#             popup.scrollToTop()
#
#     def _refreshModel(self, prefix=None):
#         if prefix is None:
#             prefix = self.completionPrefix()
#         prefix = prefix.lower()
#
#         if prefix:
#             matches = [item for item in self.list if self._matchesWordStart(item, prefix)]
#         else:
#             matches = list(self.list)
#
#         # Most points first, ties alphabetical
#         matches.sort(key=lambda item: (-self.scores.get(item, 0), item.lower()))
#         self._model.setStringList(matches)
#         # Scroll after Qt has finished updating the popup
#         QTimer.singleShot(0, self._scrollPopupToTop)
#
#     @staticmethod
#     def _matchesWordStart(item, prefix):
#         """True if prefix matches the start of any word in item."""
#         low = item.lower()
#         pos = low.find(prefix)
#         while pos != -1:
#             if pos == 0 or not low[pos - 1].isalnum():
#                 return True
#             pos = low.find(prefix, pos + 1)
#         return False
#
#     def registerChoice(self, item):
#         """Give an item one point. Called automatically when picked in the popup."""
#         if item in self.list:
#             self.current_score = self.current_score + 1
#             self.scores[item] = self.current_score
#             # if self.file_name:
#             #     self.__saveScores()
#
#     # ---------- popup key handling ----------
#     def eventFilter(self, obj, event):
#         if obj is self.popup() and event.type() == QEvent.Type.KeyPress:
#             if event.key() == Qt.Key.Key_Delete:
#                 index = self.popup().currentIndex()
#                 if index.isValid():
#                     item = index.data()
#                     # Defer the removal until Qt has finished handling the key
#                     QTimer.singleShot(0, lambda it=item: self.removeItem(it))
#                     return True
#         return super().eventFilter(obj, event)
#
#     def eventFilter(self, obj, event):
#         # obj is the popup's QListView
#         if obj is self.popup() and event.type() == QEvent.Type.KeyPress:
#             if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
#                 index = self.popup().currentIndex()
#                 if index.isValid():
#                     item = index.data()
#                     self.removeItem(item)
#                     return True  # swallow the key so it doesn't do anything else
#         return super().eventFilter(obj, event)
#
#     # ---------- list management ----------
#
#     def removeItem(self, item):
#         if item in self.list:
#             self.list.remove(item)
#             self.scores.pop(item, None)
#             self._refreshModel()
#             if self.file_name:
#                 self.__saveFile()
# #                self.__saveScores()
#
#     def collectItem(self, list_item):
#         if not list_item in self.list:
#             self.list.append(list_item)
#             self.current_score = self.current_score + 1
#             self.scores[list_item] = self.current_score
#             self._refreshModel()
#             if self.file_name != "":
#                 self.__appendFile([list_item])
#
#     def collectItems(self, list_items=[]):
#         appended_list_items = []
#         for list_item in list_items:
#             if not list_item in self.list:
#                 self.list.append(list_item)
#                 appended_list_items.append(list_item)
#                 self.scores[list_item] = self.scores.get(list_item, 0) + 1
#
#         if appended_list_items != []:
#             self._refreshModel()
#             if self.file_name != "":
#                 self.__appendFile(appended_list_items)
#
#     # ---------- files ----------
#
#     def setFileName(self, file_name):
#         if file_name != self.file_name:
#             self.file_name = file_name
#             self.__prepareFile()
#
#     def __prepareFile(self):
#         if os.path.isfile(self.file_name):
#             list_in_memory = self.list
#             self.list = self.__loadFromFile()
#             self.collectItems(list_in_memory)
#         else:
#             with open(self.file_name, "w") as outfile:
#                 for list_item in self.list:
#                     outfile.write(list_item + '\n')
#
#         # for item, points in self.__loadScores().items():
#         #     self.scores[item] = self.scores.get(item, 0) + points
#         self._refreshModel()
#
#     def __appendFile(self, list_items):
#         with open(self.file_name, 'a') as outfile:
#             for list_item in list_items:
#                 outfile.write(list_item + '\n')
#
#     def __saveFile(self):
#         # Full rewrite needed since removal can't just append
#         with open(self.file_name, "w") as outfile:
#             for list_item in self.list:
#                 outfile.write(list_item + '\n')
#
#     def __loadFromFile(self):
#         result = []
#         with open(self.file_name, 'r') as infile:
#             for list_item in infile:
#                 result.append(list_item.strip())
#         return result
