#
# Copyright Robert Yokota
# 
# Licensed under the Apache License, Version 2.0 (the "License")
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
# 
# Derived from the following code:
#
#   Project name: jsonata-java
#   Copyright Dashjoin GmbH. https://dashjoin.com
#   Licensed under the Apache License, Version 2.0 (the "License")
#
#   Project name: JSONata4Java
#   (c) Copyright 2018, 2019 IBM Corporation
#   Licensed under the Apache License, Version 2.0 (the "License")
#   1 New Orchard Road,
#   Armonk, New York, 10504-1722
#   United States
#   +1 914 499 1900
#   support: Nathaniel Mills wnm3@us.ibm.com
#

import datetime
import functools
import math
import re
import sys
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Iterator, Optional, Sequence

from jsonata import constants, jexception


class DateTimeUtils:
    _few = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
            "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
    _ordinals = ["Zeroth", "First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth",
                 "Tenth", "Eleventh", "Twelfth", "Thirteenth", "Fourteenth", "Fifteenth", "Sixteenth", "Seventeenth",
                 "Eighteenth", "Nineteenth"]
    _decades = ["Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety", "Hundred"]
    _magnitudes = ["Thousand", "Million", "Billion", "Trillion"]

    @staticmethod
    def number_to_words(value: int, ordinal: bool) -> str:
        return DateTimeUtils._lookup(value, False, ordinal)

    @staticmethod
    def _lookup(num: int, prev: int, ordinal: bool) -> str:
        if num <= 19:
            words = (" and " if prev else "") + (
                DateTimeUtils._ordinals[int(num)] if ordinal else DateTimeUtils._few[int(num)])
        elif num < 100:
            tens = math.trunc(int(num) / float(10))
            remainder = int(math.fmod(int(num), 10))
            words = (" and " if prev else "") + DateTimeUtils._decades[tens - 2]
            if remainder > 0:
                words += "-" + DateTimeUtils._lookup(remainder, False, ordinal)
            elif ordinal:
                words = words[0:len(words) - 1] + "ieth"
        elif num < 1000:
            hundreds = math.trunc(int(num) / float(100))
            remainder = int(math.fmod(int(num), 100))
            words = (", " if prev else "") + DateTimeUtils._few[hundreds] + " Hundred"
            if remainder > 0:
                words += DateTimeUtils._lookup(remainder, True, ordinal)
            elif ordinal:
                words += "th"
        else:
            num = float(num)  # like the jsonata-js reference, which has no larger integers
            mag = int(math.floor(math.log10(num) / 3))
            if mag > len(DateTimeUtils._magnitudes):
                mag = len(DateTimeUtils._magnitudes)  # the largest word
            factor = float(10 ** (mag * 3))
            mant = math.floor(num / factor)
            remainder = num - mant * factor
            words = ((", " if prev else "") + DateTimeUtils._lookup(mant, False, False) +
                     " " + str(DateTimeUtils._magnitudes[mag - 1]))
            if remainder > 0:
                words += DateTimeUtils._lookup(remainder, True, ordinal)
            elif ordinal:
                words += "th"
        return words

    _word_values = {}

    @staticmethod
    def _static_initializer():
        i = 0
        while i < len(DateTimeUtils._few):
            DateTimeUtils._word_values[DateTimeUtils._few[i].casefold()] = i
            i += 1
        i = 0
        while i < len(DateTimeUtils._ordinals):
            DateTimeUtils._word_values[DateTimeUtils._ordinals[i].casefold()] = i
            i += 1
        i = 0
        while i < len(DateTimeUtils._decades):
            lword = DateTimeUtils._decades[i].casefold()
            DateTimeUtils._word_values[lword] = (i + 2) * 10
            DateTimeUtils._word_values[lword[0:len(lword) - 1] + "ieth"] = DateTimeUtils._word_values[lword]
            i += 1
        DateTimeUtils._word_values["hundredth"] = 100
        DateTimeUtils._word_values["hundreth"] = 100
        i = 0
        while i < len(DateTimeUtils._magnitudes):
            lword = DateTimeUtils._magnitudes[i].casefold()
            val = int(10 ** ((i + 1) * 3))
            DateTimeUtils._word_values[lword] = val
            DateTimeUtils._word_values[lword + "th"] = val
            i += 1
        i = 0
        while i < len(DateTimeUtils._few):
            DateTimeUtils._word_values_long[DateTimeUtils._few[i].casefold()] = int(i)
            i += 1
        i = 0
        while i < len(DateTimeUtils._ordinals):
            DateTimeUtils._word_values_long[DateTimeUtils._ordinals[i].casefold()] = int(i)
            i += 1
        i = 0
        while i < len(DateTimeUtils._decades):
            lword = DateTimeUtils._decades[i].casefold()
            DateTimeUtils._word_values_long[lword] = int((i + 2)) * 10
            DateTimeUtils._word_values_long[lword[0:len(lword) - 1] + "ieth"] = DateTimeUtils._word_values_long[lword]
            i += 1
        DateTimeUtils._word_values_long["hundredth"] = 100
        DateTimeUtils._word_values_long["hundreth"] = 100
        i = 0
        while i < len(DateTimeUtils._magnitudes):
            lword = DateTimeUtils._magnitudes[i].casefold()
            val = int(10 ** ((i + 1) * 3))
            DateTimeUtils._word_values_long[lword] = val
            DateTimeUtils._word_values_long[lword + "th"] = val
            i += 1
        # The longest words first, so that "fourth" is not read as "four", whatever follows it
        for word in sorted([*DateTimeUtils._word_values, "and"], key=lambda word: (-len(word), word)) + ["-", ",", " "]:
            DateTimeUtils._number_words.setdefault(word[0].upper(), []).append(word.upper())

    _word_values_long = {}

    @staticmethod
    def _normalize_spaces(text: str) -> str:
        # The byte order mark is a space in JavaScript, but not in Python
        return text.replace("\ufeff", " ")

    @staticmethod
    def words_to_number(text: str) -> int:
        parts = re.split(",\\s|\\sand\\s|[\\s\\-]", DateTimeUtils._normalize_spaces(text))
        values = [DateTimeUtils._word_values[part] for i, part in enumerate(parts)]
        segs = deque()
        segs.append(0)
        for value in values:
            if value < 100:
                top = segs.pop()
                if top >= 1000:
                    segs.append(top)
                    top = 0
                segs.append(top + value)
            else:
                segs.append(segs.pop() * value)
        return sum(segs)

    #
    # long version of above
    #     
    @staticmethod
    def words_to_long(text: str) -> int:
        parts = re.split(",\\s|\\sand\\s|[\\s\\-]", text)
        values = [DateTimeUtils._word_values_long[part] for i, part in enumerate(parts)]
        segs = deque()
        segs.append(int(0))
        for value in values:
            if value < 100:
                top = segs.pop()
                if top >= 1000:
                    segs.append(top)
                    top = int(0)
                segs.append(top + value)
            else:
                segs.append(segs.pop() * value)
        return sum(segs)

    class RomanNumeral:
        _value: int
        _letters: str

        def __init__(self, value, letters):
            self._value = value
            self._letters = letters

        def get_value(self) -> int:
            return self._value

        def get_letters(self) -> str:
            return self._letters

    @staticmethod
    def _create_roman_values() -> dict[str, int]:
        values = {"M": 1000, "D": 500, "C": 100, "L": 50, "X": 10, "V": 5, "I": 1}
        return values

    _roman_numerals = [RomanNumeral(1000, "m"), RomanNumeral(900, "cm"), RomanNumeral(500, "d"),
                       RomanNumeral(400, "cd"),
                       RomanNumeral(100, "c"), RomanNumeral(90, "xc"), RomanNumeral(50, "l"), RomanNumeral(40, "xl"),
                       RomanNumeral(10, "x"), RomanNumeral(9, "ix"), RomanNumeral(5, "v"), RomanNumeral(4, "iv"),
                       RomanNumeral(1, "i")]

    # The largest number formatted in Roman numerals, as in the jsonata-js reference.
    # Larger numbers are formatted with digits.
    _MAX_ROMAN = 10_000_000

    _roman_values = _create_roman_values.__func__()

    @staticmethod
    def _decimal_to_roman(value: int) -> str:
        roman = ""
        for numeral in DateTimeUtils._roman_numerals:
            count, value = divmod(value, numeral.get_value())
            roman += numeral.get_letters() * count
        return roman

    @staticmethod
    def roman_to_decimal(roman: str) -> int:
        decimal = 0
        max = 1
        for i, digit in enumerate(reversed(roman)):
            value = DateTimeUtils._roman_values[digit]
            if value < max:
                decimal -= value
            else:
                max = value
                decimal += value
        return decimal

    @staticmethod
    def _decimal_to_letters(value: int, a_char: str) -> str:
        letters = []
        a_code = a_char[0]
        while value > 0:
            letters.insert(0, chr((value - 1) % 26 + ord(a_code)))
            value = math.trunc((value - 1) / float(26))
        return "".join(letters)

    @staticmethod
    def format_integer(value: int, picture: Optional[str]) -> str:
        format = DateTimeUtils._analyse_integer_picture(picture)
        return DateTimeUtils._format_integer(value, format)

    @staticmethod
    def parse_integer(value: Optional[str], picture: Optional[str]) -> Optional[int]:
        format_spec = DateTimeUtils._analyse_integer_picture(picture)
        match_spec = DateTimeUtils._generate_component_matcher(None, format_spec)
        # //const fullRegex = '^' + matchSpec.regex + '$'
        # //const matcher = new RegExp(fullRegex)
        # // TODO validate input based on the matcher regex
        result = match_spec.parse(value)
        return result

    class Formats(Enum):
        DECIMAL = "decimal"
        LETTERS = "letters"
        ROMAN = "roman"
        WORDS = "words"
        SEQUENCE = "sequence"

    class TCase(Enum):
        UPPER = "upper"
        LOWER = "lower"
        TITLE = "title"

    class Format:
        type: str
        primary: 'DateTimeUtils.Formats'
        caseType: 'DateTimeUtils.TCase'
        ordinal: bool
        zeroCode: int
        mandatoryDigits: int
        optionalDigits: int
        parse_width: int
        regular: bool
        groupingSeparators: list['DateTimeUtils.GroupingSeparator']
        token: Optional[str]

        def __init__(self):
            self.type = "integer"
            self.primary = DateTimeUtils.Formats.DECIMAL
            self.case_type = DateTimeUtils.TCase.LOWER
            self.ordinal = False
            self.zeroCode = 0
            self.mandatoryDigits = 0
            self.optionalDigits = 0
            self.parse_width = 0  # for parsing: the number of digits if directly followed by another number, or else 0
            self.regular = False
            self.groupingSeparators = []
            self.token = None

    class GroupingSeparator:
        position: int
        character: str

        def __init__(self, position, character):
            self.position = position
            self.character = character

    @staticmethod
    def _create_suffix_map() -> dict[str, str]:
        suffix = {"1": "st", "2": "nd", "3": "rd"}
        return suffix

    _suffix123 = _create_suffix_map.__func__()

    @staticmethod
    def _format_integer(value: int, format: Optional[Format]) -> str:
        from jsonata import functions
        formatted_integer = ""
        negative = value < 0
        value = abs(value)
        if format.primary == DateTimeUtils.Formats.LETTERS:
            formatted_integer = DateTimeUtils._decimal_to_letters(int(value),
                                                                  "A" if format.case_type == DateTimeUtils.TCase.UPPER else "a")
        elif format.primary == DateTimeUtils.Formats.ROMAN:
            if value > DateTimeUtils._MAX_ROMAN:
                formatted_integer = str(int(value))
            else:
                formatted_integer = DateTimeUtils._decimal_to_roman(int(value))
            if format.case_type == DateTimeUtils.TCase.UPPER:
                formatted_integer = formatted_integer.upper()
        elif format.primary == DateTimeUtils.Formats.WORDS:
            formatted_integer = DateTimeUtils.number_to_words(value, format.ordinal)
            if format.case_type == DateTimeUtils.TCase.UPPER:
                formatted_integer = formatted_integer.upper()
            elif format.case_type == DateTimeUtils.TCase.LOWER:
                formatted_integer = formatted_integer.casefold()
        elif format.primary == DateTimeUtils.Formats.DECIMAL:
            formatted_integer = str(value)
            pad_length = format.mandatoryDigits - len(formatted_integer)
            if pad_length > 0:
                formatted_integer = functions.Functions.left_pad(formatted_integer, format.mandatoryDigits, "0")
            if format.zeroCode != 0x30:
                chars = list(formatted_integer)
                i = 0
                while i < len(chars):
                    chars[i] = chr(ord(chars[i]) + format.zeroCode - 0x30)
                    i += 1
                formatted_integer = ''.join(chars)
            if format.regular:
                n = int((len(formatted_integer) - 1) / format.groupingSeparators[0].position)
                for i in range(n, 0, -1):
                    pos = len(formatted_integer) - i * format.groupingSeparators[0].position
                    formatted_integer = formatted_integer[0:pos] + format.groupingSeparators[
                        0].character + formatted_integer[pos:]
            else:
                format.groupingSeparators.reverse()
                for separator in format.groupingSeparators:
                    pos = len(formatted_integer) - separator.position
                    if pos <= 0:
                        continue  # no digits before the separator
                    formatted_integer = formatted_integer[0:pos] + separator.character + formatted_integer[pos:]

            if format.ordinal:
                last_digit = formatted_integer[len(formatted_integer) - 1:]
                suffix = DateTimeUtils._suffix123.get(last_digit)
                if suffix is None or (
                        len(formatted_integer) > 1 and formatted_integer[len(formatted_integer) - 2] == '1'):
                    suffix = "th"
                formatted_integer += suffix
        elif format.primary == DateTimeUtils.Formats.SEQUENCE:
            raise RuntimeError(constants.Constants.ERR_MSG_SEQUENCE_UNSUPPORTED.format(format.token))
        if negative:
            formatted_integer = "-" + formatted_integer

        return formatted_integer

    _decimal_groups = [0x30, 0x0660, 0x06F0, 0x07C0, 0x0966, 0x09E6, 0x0A66, 0x0AE6, 0x0B66, 0x0BE6, 0x0C66, 0x0CE6,
                       0x0D66, 0x0DE6, 0x0E50, 0x0ED0, 0x0F20, 0x1040, 0x1090, 0x17E0, 0x1810, 0x1946, 0x19D0, 0x1A80,
                       0x1A90, 0x1B50, 0x1BB0, 0x1C40, 0x1C50, 0xA620, 0xA8D0, 0xA900, 0xA9D0, 0xA9F0, 0xAA50, 0xABF0,
                       0xFF10]

    @staticmethod
    def _analyse_integer_picture(picture: Optional[str]) -> Format:
        format = DateTimeUtils.Format()
        primary_format = None
        format_modifier = None
        semicolon = picture.rfind(";")
        if semicolon == -1:
            primary_format = picture
        else:
            primary_format = picture[0:semicolon]
            format_modifier = picture[semicolon + 1:]
            if format_modifier.startswith('o'):
                format.ordinal = True

        if primary_format == "A":
            format.case_type = DateTimeUtils.TCase.UPPER
            format.primary = DateTimeUtils.Formats.LETTERS
        elif primary_format == "a":
            format.primary = DateTimeUtils.Formats.LETTERS
        elif primary_format == "I":
            format.case_type = DateTimeUtils.TCase.UPPER
            format.primary = DateTimeUtils.Formats.ROMAN
        elif primary_format == "i":
            format.primary = DateTimeUtils.Formats.ROMAN
        elif primary_format == "W":
            format.case_type = DateTimeUtils.TCase.UPPER
            format.primary = DateTimeUtils.Formats.WORDS
        elif primary_format == "Ww":
            format.case_type = DateTimeUtils.TCase.TITLE
            format.primary = DateTimeUtils.Formats.WORDS
        elif primary_format == "w":
            format.primary = DateTimeUtils.Formats.WORDS
        else:
            zero_code = None
            mandatory_digits = 0
            optional_digits = 0
            grouping_separators = []
            separator_position = 0
            format_codepoints = list(primary_format)
            # ArrayUtils.reverse(format_codepoints)
            for ix, code_point in enumerate(reversed(format_codepoints)):
                digit = False
                i = 0
                while i < len(DateTimeUtils._decimal_groups):
                    group = DateTimeUtils._decimal_groups[i]
                    if chr(group) <= code_point <= chr(group + 9):
                        digit = True
                        mandatory_digits += 1
                        separator_position += 1
                        if zero_code is None:
                            zero_code = group
                        elif group != zero_code:
                            raise RuntimeError(constants.Constants.ERR_MSG_DIFF_DECIMAL_GROUP)
                        break
                    i += 1
                if not digit:
                    if code_point == chr(0x23):
                        separator_position += 1
                        optional_digits += 1
                    else:
                        grouping_separators.append(DateTimeUtils.GroupingSeparator(separator_position, code_point))
            if mandatory_digits > 0:
                format.primary = DateTimeUtils.Formats.DECIMAL
                format.zeroCode = zero_code
                format.mandatoryDigits = mandatory_digits
                format.optionalDigits = optional_digits

                regular = DateTimeUtils._get_regular_repeat(grouping_separators)
                if regular > 0:
                    format.regular = True
                    format.groupingSeparators.append(
                        DateTimeUtils.GroupingSeparator(regular, grouping_separators[0].character))
                else:
                    format.regular = False
                    format.groupingSeparators = grouping_separators
            else:
                format.primary = DateTimeUtils.Formats.SEQUENCE
                format.token = primary_format

        return format

    @staticmethod
    def _get_regular_repeat(separators: Sequence['DateTimeUtils.GroupingSeparator']) -> int:
        if not separators:
            return 0

        sep_char = separators[0].character
        for i in range(1, len(separators)):
            if separators[i].character != sep_char:
                return 0

        indexes = [separator.position for separator in separators]
        factor = int(functools.reduce(math.gcd, indexes))
        positions = set(indexes)
        for index in range(1, len(indexes) + 1):
            if index * factor not in positions:
                return 0
        return factor

    @staticmethod
    def _create_default_presentation_modifiers() -> dict[str, str]:
        map = {'Y': "1", 'M': "1", 'D': "1", 'd': "1", 'F': "n", 'W': "1", 'w': "1", 'X': "1", 'x': "1", 'H': "1",
               'h': "1", 'P': "n", 'm': "01", 's': "01", 'f': "1", 'Z': "01:01", 'z': "01:01", 'C': "n", 'E': "n"}
        return map

    _default_presentation_modifiers = _create_default_presentation_modifiers.__func__()

    class PictureFormat:
        type: str
        parts: list['DateTimeUtils.SpecPart']

        def __init__(self, type):
            self.type = type
            self.parts = []

        def add_literal(self, picture: str, start: int, end: int) -> None:
            if end > start:
                literal = picture[start:end]
                if literal == "]]":
                    # handle special case where picture ends with ]], split yields empty array
                    literal = "]"
                else:
                    literal = "]".join(literal.split("]]"))
                self.parts.append(DateTimeUtils.SpecPart("literal", value=literal))

    class SpecPart:
        type: str
        value: Optional[str]
        component: str
        width: (int, int)
        presentation1: Optional[str]
        presentation2: Optional[str]
        ordinal: bool
        names: 'Optional[DateTimeUtils.TCase]'
        integerFormat: 'Optional[DateTimeUtils.Format]'
        n: int

        def __init__(self, type, component=None, value=None):
            self.type = type
            self.component = component
            self.value = value

            self.width = None
            self.presentation1 = None
            self.presentation2 = None
            self.ordinal = False
            self.names = None
            self.integerFormat = None
            self.n = 0

    @staticmethod
    def _analyse_datetime_picture(picture: str) -> PictureFormat:
        format = DateTimeUtils.PictureFormat("datetime")
        start = 0
        pos = 0
        while pos < len(picture):
            if picture[pos] == '[':
                # check it's not a doubled [[
                if pos + 1 < len(picture) and picture[pos + 1] == '[':
                    # literal [
                    format.add_literal(picture, start, pos)
                    format.parts.append(DateTimeUtils.SpecPart("literal", value="["))
                    pos += 2
                    start = pos
                    continue
                format.add_literal(picture, start, pos)
                start = pos
                pos = picture.find("]", start)
                if pos == -1:
                    raise RuntimeError(constants.Constants.ERR_MSG_NO_CLOSING_BRACKET)
                marker = picture[start + 1:pos]
                marker = "".join(re.split("\\s+", DateTimeUtils._normalize_spaces(marker)))
                def_ = DateTimeUtils.SpecPart("marker", component=marker[0])
                comma = marker.rfind(",")
                pres_mod = None
                if comma != -1:
                    width_mod = marker[comma + 1:]
                    dash = width_mod.find("-")
                    min = None
                    max = None
                    if dash == -1:
                        min = width_mod
                    else:
                        min = width_mod[0:dash]
                        max = width_mod[dash + 1:]
                    def_.width = (DateTimeUtils._parse_width(min), DateTimeUtils._parse_width(max))
                    pres_mod = marker[1:comma]
                else:
                    pres_mod = marker[1:]
                if len(pres_mod) == 1:
                    def_.presentation1 = pres_mod
                elif len(pres_mod) > 1:
                    last_char = pres_mod[len(pres_mod) - 1]
                    if "atco".find(last_char) != -1:
                        def_.presentation2 = last_char
                        if last_char == 'o':
                            def_.ordinal = True
                        def_.presentation1 = pres_mod[0:len(pres_mod) - 1]
                    else:
                        def_.presentation1 = pres_mod
                else:
                    def_.presentation1 = DateTimeUtils._default_presentation_modifiers[def_.component]
                if def_.presentation1 is None:
                    raise RuntimeError(constants.Constants.ERR_MSG_UNKNOWN_COMPONENT_SPECIFIER.format(def_.component))
                if def_.presentation1[0] == 'n':
                    def_.names = DateTimeUtils.TCase.LOWER
                elif def_.presentation1[0] == 'N':
                    if len(def_.presentation1) > 1 and def_.presentation1[1] == 'n':
                        def_.names = DateTimeUtils.TCase.TITLE
                    else:
                        def_.names = DateTimeUtils.TCase.UPPER
                elif "YMDdFWwXxHhmsf".find(def_.component) != -1:
                    integer_pattern = def_.presentation1
                    if def_.presentation2 is not None:
                        integer_pattern += ";" + def_.presentation2
                    def_.integerFormat = DateTimeUtils._analyse_integer_picture(integer_pattern)
                    def_.integerFormat.ordinal = def_.ordinal
                    if def_.width is not None and def_.width[0] is not None:
                        if def_.integerFormat.mandatoryDigits < def_.width[0]:
                            def_.integerFormat.mandatoryDigits = def_.width[0]
                    if def_.component == 'Y':
                        def_.n = -1
                        if def_.width is not None and def_.width[1] is not None:
                            def_.n = def_.width[1]
                            def_.integerFormat.mandatoryDigits = def_.n
                        elif def_.integerFormat.primary == DateTimeUtils.Formats.DECIMAL:
                            w = def_.integerFormat.mandatoryDigits + def_.integerFormat.optionalDigits
                            if w >= 2:
                                def_.n = w
                if def_.integerFormat is not None and format.parts and (
                        def_.integerFormat.primary == DateTimeUtils.Formats.DECIMAL or def_.component == 'f'):
                    # If this number directly follows another one, then the number of digits of the previous one
                    # must be fixed for parsing
                    previous = format.parts[-1].integerFormat
                    if previous is not None:
                        previous.parse_width = previous.mandatoryDigits
                if def_.component == 'Z' or def_.component == 'z':
                    # an offset has no ordinal form, so the 'o' modifier is ignored
                    def_.integerFormat = DateTimeUtils._analyse_integer_picture(def_.presentation1)
                format.parts.append(def_)
                start = pos + 1
            pos += 1
        format.add_literal(picture, start, pos)
        return format

    # The largest width modifier allowed, as in the jsonata-js reference
    _MAX_WIDTH = 100

    @staticmethod
    def _parse_width(wm: Optional[str]) -> Optional[int]:
        if wm is None or wm == "*":
            return None
        width = int(wm)
        if width > DateTimeUtils._MAX_WIDTH:
            # it would produce a long string from a small expression
            raise jexception.JException("D3142", -1, wm)
        return width

    _days = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    _months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]

    _iso8601_spec = None
    _EPOCH = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)

    @staticmethod
    def format_datetime(millis: int, picture: Optional[str], timezone: Optional[str]) -> Optional[str]:
        offset_hours = 0
        offset_minutes = 0

        if timezone is not None:
            offset = int(timezone)
            offset_hours = math.trunc(offset / float(100))
            offset_minutes = int(math.fmod(offset, 100))
        format_spec = None
        if picture is None:
            if DateTimeUtils._iso8601_spec is None:
                DateTimeUtils._iso8601_spec = DateTimeUtils._analyse_datetime_picture(
                    "[Y0001]-[M01]-[D01]T[H01]:[m01]:[s01].[f001][Z01:01t]")
            format_spec = DateTimeUtils._iso8601_spec
        else:
            format_spec = DateTimeUtils._analyse_datetime_picture(picture)

        offset_millis = (60 * offset_hours + offset_minutes) * 60 * 1000
        # not fromtimestamp, which takes seconds as a float, and so is not exact to the millisecond in the far future
        representable = True
        try:
            date_time = DateTimeUtils._EPOCH + datetime.timedelta(milliseconds=int(millis) + offset_millis)
        except OverflowError:
            # datetime can't represent this date. Format another one, as some errors in the picture are only found then
            representable = False
            date_time = DateTimeUtils._EPOCH
        parts = []
        for part in format_spec.parts:
            if part.type == "literal":
                parts.append(part.value)
            else:
                parts.append(DateTimeUtils._format_component(date_time, part, offset_hours, offset_minutes))

        return ''.join(parts) if representable else None

    @staticmethod
    def _format_component(date: datetime.datetime, marker_spec: SpecPart, offset_hours: int,
                          offset_minutes: int) -> str:
        component_value = DateTimeUtils._get_datetime_fragment(date, marker_spec.component)

        if "YMDdFWwXxHhms".find(marker_spec.component) != -1:
            if marker_spec.component == 'Y':
                if marker_spec.n != -1:
                    component_value = str(int((int(math.fmod(int(float(component_value)), 10 ** marker_spec.n)))))
            if marker_spec.names is not None:
                if marker_spec.component == 'M' or marker_spec.component == 'x':
                    component_value = DateTimeUtils._months[int(float(component_value)) - 1]
                elif marker_spec.component == 'F':
                    component_value = DateTimeUtils._days[int(float(component_value))]
                else:
                    raise RuntimeError(constants.Constants.ERR_MSG_INVALID_NAME_MODIFIER.format(marker_spec.component))
                if marker_spec.names == DateTimeUtils.TCase.UPPER:
                    component_value = component_value.upper()
                elif marker_spec.names == DateTimeUtils.TCase.LOWER:
                    component_value = component_value.casefold()
                if marker_spec.width is not None and marker_spec.width[1] is not None:
                    component_value = component_value[0:marker_spec.width[1]]
            else:
                component_value = DateTimeUtils._format_integer(int(float(component_value)), marker_spec.integerFormat)
        elif marker_spec.component == 'f':
            millis = int(float(component_value))
            if marker_spec.integerFormat.primary == DateTimeUtils.Formats.DECIMAL:
                component_value = DateTimeUtils._format_fractional_seconds(millis, marker_spec)
            else:
                component_value = DateTimeUtils._format_integer(millis, marker_spec.integerFormat)
        elif marker_spec.component == 'Z' or marker_spec.component == 'z':
            offset = offset_hours * 100 + offset_minutes
            # Format the magnitude and add the sign once, so that it is not repeated on the minutes
            # or lost when the hours are zero
            if marker_spec.integerFormat.regular:
                component_value = DateTimeUtils._format_integer(abs(offset), marker_spec.integerFormat)
            else:
                num_digits = marker_spec.integerFormat.mandatoryDigits
                if num_digits == 1 or num_digits == 2:
                    component_value = DateTimeUtils._format_integer(abs(offset_hours), marker_spec.integerFormat)
                    if offset_minutes != 0:
                        component_value += ":" + DateTimeUtils.format_integer(abs(offset_minutes), "00")
                elif num_digits == 3 or num_digits == 4:
                    component_value = DateTimeUtils._format_integer(abs(offset), marker_spec.integerFormat)
                else:
                    raise RuntimeError(constants.Constants.ERR_MSG_TIMEZONE_FORMAT)
            component_value = ("-" if offset < 0 else "+") + component_value
            if marker_spec.component == 'z':
                component_value = "GMT" + component_value
            if offset == 0 and marker_spec.presentation2 is not None and marker_spec.presentation2 == 't':
                component_value = "Z"
        elif marker_spec.component == 'P':
            # §9.8.4.7 Formatting Other Components
            # Formatting P for am/pm
            # getDateTimeFragment() always returns am/pm lower case so check for UPPER here
            if marker_spec.names == DateTimeUtils.TCase.UPPER:
                component_value = component_value.upper()
        return component_value

    @staticmethod
    def _fractional_seconds_digits(marker_spec: SpecPart) -> tuple[int, int]:
        """The least and most digits of fractional seconds"""
        # The empty modifier keeps any semicolon in the picture a grouping separator
        format = DateTimeUtils._analyse_integer_picture(marker_spec.presentation1 + ";")
        min_digits = format.mandatoryDigits
        max_digits = min_digits + format.optionalDigits
        if marker_spec.width is not None:
            min_width, max_width = marker_spec.width
            if min_width is not None:
                min_digits = max(min_digits, min_width)
            max_digits = max(max_digits, min_digits)
            if max_width is not None:
                max_digits = max(max_digits, max_width)
        elif len(marker_spec.presentation1) == 1:
            max_digits = 3  # a single digit allows the full millisecond precision
        return min_digits, max_digits

    @staticmethod
    def _format_fractional_seconds(millis: int, marker_spec: SpecPart) -> str:
        # XPath F&O 9.8.4.5: a decimal fraction is padded and truncated on the right, so 29 ms is .029 with [f1]
        # and .02 with [f01].
        picture = marker_spec.presentation1
        # The empty modifier keeps any semicolon in the picture a grouping separator
        format = DateTimeUtils._analyse_integer_picture(picture + ";")
        min_digits, max_digits = DateTimeUtils._fractional_seconds_digits(marker_spec)

        fraction = str(millis).zfill(3).rstrip("0").ljust(min_digits, "0")[:max_digits]
        digits = [chr(format.zeroCode + int(digit)) for digit in fraction]
        # Grouping separators are placed by counting digits from the left
        position = 0
        for character in picture:
            if character == "#" or format.zeroCode <= ord(character) <= format.zeroCode + 9:
                position += 1
            elif position < len(digits):
                digits[position] = character + digits[position]
        return "".join(digits)

    @staticmethod
    def _get_datetime_fragment(date: datetime.datetime, component: str) -> str:
        component_value = ""
        if component == 'Y':  # year
            component_value = str(date.year)
        elif component == 'M':  # month in year
            component_value = str(date.month)
        elif component == 'D':  # day in month
            component_value = str(date.day)
        elif component == 'd':  # day in year
            component_value = str(date.timetuple().tm_yday)
        elif component == 'F':  # day of week
            component_value = str(date.isoweekday())
        elif component == 'W':  # week in year
            component_value = str(date.isocalendar().week)
        elif component == 'w':  # week in month
            component_value = str(DateTimeUtils.week_in_month(date))
        elif component == 'X':
            component_value = str(DateTimeUtils.iso_week_numbering_year(date))
        elif component == 'x':
            component_value = str(DateTimeUtils.iso_week_numbering_month(date))
        elif component == 'H':  # hour in day (24 hours)
            component_value = str(date.hour)
        elif component == 'h':  # hour in day (12 hours)
            hour = date.hour
            if hour > 12:
                hour -= 12
            elif hour == 0:
                hour = 12
            component_value = str(hour)
        elif component == 'P':
            component_value = "am" if date.hour < 12 else "pm"
        elif component == 'm':
            component_value = str(date.minute)
        elif component == 's':
            component_value = str(date.second)
        elif component == 'f':
            component_value = str(date.microsecond / 1000.0)
        elif component == 'Z' or component == 'z':
            pass
        elif component == 'C':
            component_value = "ISO"
        elif component == 'E':
            component_value = "ISO"
        return component_value

    @staticmethod
    def week_in_month(dt: datetime.datetime) -> int:
        this_month = DateTimeUtils.YearMonth(dt.year, dt.month)
        start_of_week1 = DateTimeUtils.start_of_first_week(this_month)
        today = datetime.date(this_month.year, this_month.month, dt.day)
        week = DateTimeUtils.delta_weeks(start_of_week1, today)
        if week > 4:
            start_of_following_month = DateTimeUtils.start_of_first_week(this_month.next_month())
            if today >= start_of_following_month:
                week = 1
        elif week < 1:
            start_of_previous_month = DateTimeUtils.start_of_first_week(this_month.previous_month())
            week = DateTimeUtils.delta_weeks(start_of_previous_month, today)
        return math.floor(week)

    @staticmethod
    def iso_week_numbering_year(dt: datetime.datetime) -> int:
        this_year = DateTimeUtils.YearMonth(dt.year, 1)
        start_of_iso_year = DateTimeUtils.start_of_first_week(this_year)
        end_of_iso_year = DateTimeUtils.start_of_first_week(this_year.next_year())
        now = datetime.date(dt.year, dt.month, dt.day)
        if now < start_of_iso_year:
            return this_year.year - 1
        elif now >= end_of_iso_year:
            return this_year.year + 1
        else:
            return this_year.year

    @staticmethod
    def iso_week_numbering_month(dt: datetime.datetime) -> int:
        this_month = DateTimeUtils.YearMonth(dt.year, dt.month)
        start_of_iso_month = DateTimeUtils.start_of_first_week(this_month)
        next_month = this_month.next_month()
        end_of_iso_month = DateTimeUtils.start_of_first_week(next_month)
        now = datetime.date(dt.year, dt.month, dt.day)
        if now < start_of_iso_month:
            return this_month.previous_month().month
        elif now >= end_of_iso_month:
            return next_month.month
        else:
            return this_month.month

    @staticmethod
    def start_of_first_week(year_month: 'DateTimeUtils.YearMonth') -> datetime.date:
        # ISO 8601 defines the first week of the year to be the week that contains the first Thursday
        # XPath F&O extends this same definition for the first week of a month
        # the week starts on a Monday - calculate the millis for the start of the first week
        # millis for given 1st Jan of that year (at 00:00 UTC)
        jan1 = datetime.date(year_month.year, year_month.month, 1)
        day_of_jan1 = jan1.isoweekday()
        # if Jan 1 is Fri, Sat or Sun, then add the number of days ( in millis) to jan1 to get the start of week 1
        return jan1 + datetime.timedelta(days=8 - day_of_jan1) if day_of_jan1 > 4 else jan1 - datetime.timedelta(
            days=day_of_jan1 - 1)

    @dataclass
    class YearMonth:
        year: int
        month: int

        def next_month(self):
            return DateTimeUtils.YearMonth(self.year + 1, 1) if self.month == 12 else DateTimeUtils.YearMonth(self.year,
                                                                                                              self.month + 1)

        def previous_month(self):
            return DateTimeUtils.YearMonth(self.year - 1, 12) if self.month == 1 else DateTimeUtils.YearMonth(self.year,
                                                                                                              self.month - 1)

        def next_year(self):
            return DateTimeUtils.YearMonth(self.year + 1, self.month)

        def previous_year(self):
            return DateTimeUtils.YearMonth(self.year - 1, self.month)

    @staticmethod
    def delta_weeks(start: datetime.date, end: datetime.date) -> int:
        return int((end - start).total_seconds() / (7 * 24 * 60 * 60) + 1)

    @staticmethod
    def _epoch_millis(value: datetime.datetime) -> int:
        delta = value - DateTimeUtils._EPOCH
        # Avoid floating-point seconds, and round down: the digits after the third are ignored, also before 1970
        return delta // datetime.timedelta(milliseconds=1)

    @staticmethod
    def parse_datetime(timestamp: Optional[str], picture: str) -> Optional[int]:
        format_spec = DateTimeUtils._analyse_datetime_picture(picture)
        match_spec = DateTimeUtils._generate_matcher(format_spec)
        values = DateTimeUtils.TimestampMatcher(match_spec.parts, timestamp).match()
        if values is not None:
            dm_a = 161
            dm_b = 130
            dm_c = 84
            dm_d = 72
            tm_a = 23
            tm_b = 47

            components = {}
            for mpart, value in zip(match_spec.parts, values):
                try:
                    components[mpart.component] = mpart.parse(value)
                except NotImplementedError:
                    # do nothing
                    pass

            if not components:
                # nothing specified
                return None

            mask = 0

            for part in "YXMxWwdD":
                mask <<= 1
                if components.get(part) is not None:
                    mask += 1
            date_a = DateTimeUtils._is_type(dm_a, mask)
            date_b = not date_a and DateTimeUtils._is_type(dm_b, mask)
            date_c = DateTimeUtils._is_type(dm_c, mask)
            date_d = not date_c and DateTimeUtils._is_type(dm_d, mask)

            mask = 0
            # am without an hour doesn't specify anything
            only_am = components.get('h') is None and components.get('P') == 0
            for part in "PHhmsf":
                mask <<= 1
                if components.get(part) is not None and not (part == 'P' and only_am):
                    mask += 1

            time_a = DateTimeUtils._is_type(tm_a, mask)
            time_b = not time_a and DateTimeUtils._is_type(tm_b, mask)

            date_comps = "Yd" if date_b else "XxwF" if date_c else "XWF" if date_d else "YMD"
            time_comps = "Phmsf" if time_b else "Hmsf"
            comps = date_comps + time_comps

            now = datetime.datetime.utcnow()

            start_specified = False
            end_specified = False
            for part in comps:
                if components.get(part) is None:
                    if start_specified:
                        components[part] = 1 if "MDd".find(part) != -1 else 0
                        end_specified = True
                    elif part == 'P':
                        components[part] = 0  # am, as in jsonata-js
                    else:
                        components[part] = int(float(DateTimeUtils._get_datetime_fragment(now, part)))
                else:
                    start_specified = True
                    if end_specified:
                        raise RuntimeError(constants.Constants.ERR_MSG_MISSING_FORMAT)
            if components.get('M') is not None and components['M'] > 0:
                components['M'] = components['M'] - 1
            else:
                components['M'] = 0
            if not date_c and not date_d and not datetime.MINYEAR <= components['Y'] <= datetime.MAXYEAR:
                # datetime can't represent this date
                return None
            if date_b:
                first_jan = datetime.datetime(components['Y'], 1, 1, 0, 0)
                first_jan = first_jan + datetime.timedelta(days=components['d'] - 1)
                components['M'] = first_jan.month - 1
                components['D'] = first_jan.day
            if date_c:
                # TODO implement this
                # parsing this format not currently supported
                raise RuntimeError(constants.Constants.ERR_MSG_MISSING_FORMAT)
            if date_d:
                # TODO implement this
                # parsing this format (ISO week date) not currently supported
                raise RuntimeError(constants.Constants.ERR_MSG_MISSING_FORMAT)
            if time_b:
                components['H'] = 0 if components['h'] == 12 else components['h']
                if components['P'] == 1:
                    components['H'] = components['H'] + 12
            cal = datetime.datetime(components['Y'], components['M'] + 1, components['D'], components['H'],
                                    components['m'], components['s'], components['f'] * 1000, datetime.timezone.utc)
            millis = DateTimeUtils._epoch_millis(cal)
            if components.get('Z') is not None:
                millis -= components['Z'] * 60 * 1000
            elif components.get('z') is not None:
                millis -= components['z'] * 60 * 1000
            return millis
        return None

    @staticmethod
    def _is_type(type: int, mask: int) -> bool:
        return ((~type & mask) == 0) and (type & mask) != 0

    @staticmethod
    def _generate_matcher(format_spec: PictureFormat) -> 'DateTimeUtils.PictureMatcher':
        matcher = DateTimeUtils.PictureMatcher()
        for part in format_spec.parts:
            res = None
            if part.type == "literal":
                res = DateTimeUtils.MatcherPart()
                res.literal = DateTimeUtils._canonicalize(part.value)
            elif part.component == 'Z' or part.component == 'z':
                separator = len(part.integerFormat.groupingSeparators) == 1 and part.integerFormat.regular
                res = DateTimeUtils.MatcherPartTimeZone(part, separator)
                res.prefix = "GMT" if part.component == 'z' else ""
                # With the 't' modifier, a UTC offset of zero is written as "Z"
                res.utc_marker = part.presentation2 == 't'
                # If directly followed by digits, the number of digits is fixed: the minutes after a separator, or
                # else the hours in [Z01], or the hours and minutes in [Z0001]
                digits = part.integerFormat.mandatoryDigits
                fixed = part.integerFormat.parse_width != 0
                if separator:
                    grouping = part.integerFormat.groupingSeparators[0]
                    res.separator = DateTimeUtils._canonicalize(grouping.character)
                    if fixed:
                        res.min_width = res.max_width = grouping.position
                else:
                    # [Z0] and [Z01] write any minutes as two digits after a colon
                    res.minutes = digits <= 2
                    if fixed and digits in (2, 4):
                        res.min_width = res.max_width = digits
            elif part.component == 'f' and part.integerFormat is not None:
                res = DateTimeUtils.MatcherPartFraction(DateTimeUtils._DIGITS)
                if (part.integerFormat.parse_width
                        and part.integerFormat.primary == DateTimeUtils.Formats.DECIMAL):
                    min_digits, max_digits = DateTimeUtils._fractional_seconds_digits(part)
                    if min_digits == max_digits:
                        res.min_width = res.max_width = min_digits
            elif part.integerFormat is not None:
                res = DateTimeUtils._generate_component_matcher(part.component, part.integerFormat)
            else:
                # The names are matched in any case, so [MN] and [Mn] read APRIL and april
                lookup = {}
                if part.component == 'M' or part.component == 'x':
                    i = 0
                    while i < len(DateTimeUtils._months):
                        if part.width is not None and part.width[1] is not None:
                            lookup[DateTimeUtils._months[i][0:part.width[1]].lower()] = i + 1
                        else:
                            lookup[DateTimeUtils._months[i].lower()] = i + 1
                        i += 1
                elif part.component == 'F':
                    i = 1
                    while i < len(DateTimeUtils._days):
                        if part.width is not None and part.width[1] is not None:
                            lookup[DateTimeUtils._days[i][0:part.width[1]].lower()] = i
                        else:
                            lookup[DateTimeUtils._days[i].lower()] = i
                        i += 1
                elif part.component == 'P':
                    lookup["am"] = 0
                    lookup["pm"] = 1
                else:
                    raise RuntimeError(constants.Constants.ERR_MSG_INVALID_NAME_MODIFIER.format(part.component))
                res = DateTimeUtils.MatcherPartLookup(lookup)
            res.component = part.component
            matcher.parts.append(res)
        return matcher

    _DIGITS = "0123456789"
    _LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    _ROMAN_DIGITS = "MDCLXVI"

    # Matches one part of a picture: a literal, a number in words, or a run of characters.
    # All text is in the form returned by _canonicalize.
    class MatcherPart:
        component: Optional[str]
        literal: Optional[str]  # the exact text
        words: bool  # a number in words
        chars: Optional[str]  # otherwise, the characters of the run
        min_width: int  # the least and most characters of the run
        max_width: Optional[int]
        ordinal: bool  # the run is followed by th, st, nd or rd
        # Only for a time zone
        prefix: Optional[str]  # the text before the sign, or None if this is not a time zone
        separator: Optional[str]  # between the hours and the minutes
        minutes: bool  # the run can be followed by a colon and two digits
        utc_marker: bool  # "Z" also matches

        def __init__(self, chars=None):
            self.component = None
            self.literal = None
            self.words = False
            self.chars = chars
            self.min_width = 1
            self.max_width = None
            self.ordinal = False
            self.prefix = None
            self.separator = None
            self.minutes = False
            self.utc_marker = False

        def parse(self, value: str) -> int:
            raise NotImplementedError

    class MatcherPartTimeZone(MatcherPart):
        _part: 'DateTimeUtils.SpecPart'
        _separator: bool

        def __init__(self, part, separator):
            super().__init__(DateTimeUtils._DIGITS)
            self._part = part
            self._separator = separator

        def parse(self, value: str) -> int:
            if value.upper() == 'Z':
                return 0
            if self._part.component == 'z':
                value = value[3:]
            # The sign applies to the whole offset, including the minutes when the hours are -00
            sign = -1 if value.startswith('-') else 1
            value = value[1:]
            offset_hours = 0
            offset_minutes = 0
            if self._separator:
                offset_hours, offset_minutes = map(int, re.findall("[0-9]+", value))
            elif ':' in value:
                hours, minutes = value.split(':')
                offset_hours = int(hours)
                offset_minutes = int(minutes)
            elif len(value) <= 2:
                offset_hours = int(value)
            else:
                # The last two digits are the minutes: 0530 or 530
                offset_hours = int(value[:-2])
                offset_minutes = int(value[-2:])
            return sign * (offset_hours * 60 + offset_minutes)

    class MatcherPartFraction(MatcherPart):

        def parse(self, value: str) -> int:
            # A decimal fraction: 5 is 500 ms. Digits after the third are ignored.
            return int(value[:3].ljust(3, "0"))

    class MatcherPartLookup(MatcherPart):
        _lookup: dict[str, int]

        def __init__(self, lookup):
            super().__init__(DateTimeUtils._LETTERS)
            self._lookup = lookup

        def parse(self, value: str) -> Optional[int]:
            # None for an unknown name, which is an error only if the component is needed
            return self._lookup.get(value.lower())

    @staticmethod
    def _generate_component_matcher(component: Optional[str], format_spec: Optional[Format]) -> MatcherPart:
        is_upper = format_spec.case_type == DateTimeUtils.TCase.UPPER
        if format_spec.primary == DateTimeUtils.Formats.LETTERS:
            matcher = DateTimeUtils.MatcherPartLetters(DateTimeUtils._LETTERS, is_upper)
        elif format_spec.primary == DateTimeUtils.Formats.ROMAN:
            matcher = DateTimeUtils.MatcherPartRoman(DateTimeUtils._ROMAN_DIGITS, is_upper)
        elif format_spec.primary == DateTimeUtils.Formats.WORDS:
            matcher = DateTimeUtils.MatcherPartWords()
        elif format_spec.primary == DateTimeUtils.Formats.DECIMAL:
            matcher = DateTimeUtils.MatcherPartDecimal(format_spec)
            if format_spec.parse_width >= 2:
                # not for a single digit, so that [Y][M][D] reads 20181123
                matcher.min_width = matcher.max_width = format_spec.parse_width
            elif component == 'Y':
                matcher.min_width = 2
                matcher.max_width = max(4, format_spec.mandatoryDigits)
            elif component is not None and component in "MDHhms":
                # [M001] is written with leading zeros
                matcher.max_width = max(2, format_spec.mandatoryDigits)
            matcher.ordinal = format_spec.ordinal
        else:
            raise RuntimeError(constants.Constants.ERR_MSG_SEQUENCE_UNSUPPORTED)
        return matcher

    class MatcherPartLetters(MatcherPart):
        _is_upper: bool

        def __init__(self, chars, is_upper):
            super().__init__(chars)
            self._is_upper = is_upper

        def parse(self, value: str) -> int:
            return DateTimeUtils.letters_to_decimal(value, 'A' if self._is_upper else 'a')

    class MatcherPartRoman(MatcherPart):
        _is_upper: bool

        def __init__(self, chars, is_upper):
            super().__init__(chars)
            self._is_upper = is_upper

        def parse(self, value: str) -> int:
            return DateTimeUtils.roman_to_decimal(value if self._is_upper else value.upper())

    class MatcherPartWords(MatcherPart):

        def __init__(self):
            super().__init__()
            self.words = True

        def parse(self, value: str) -> int:
            return DateTimeUtils.words_to_number(value.casefold())

    class MatcherPartDecimal(MatcherPart):
        _format_spec: 'DateTimeUtils.Format'

        def __init__(self, format_spec):
            super().__init__(DateTimeUtils._DIGITS)
            self._format_spec = format_spec

        def parse(self, value: str) -> int:
            digits = value
            if self._format_spec.ordinal:
                digits = value[0:len(value) - 2]
            for character in {separator.character for separator in self._format_spec.groupingSeparators}:
                digits = digits.replace(character, "")
            zero = self._format_spec.zeroCode
            digits = "".join(chr(ord(c) - zero + 0x30) if zero <= ord(c) <= zero + 9 else c for c in digits)
            return int(DateTimeUtils._normalize_spaces(digits))

    # More letters than this are always a number that is out of range in JSONata
    _MAX_LETTERS = 218

    @staticmethod
    def letters_to_decimal(letters: str, a_char: str) -> int:
        if len(letters) <= DateTimeUtils._MAX_LETTERS:
            decimal = 0
            for letter in letters:
                decimal = decimal * 26 + ord(letter) - ord(a_char) + 1
            if decimal <= sys.float_info.max:
                return decimal
        raise jexception.JException("D1001", -1, letters[:20] + "...")

    class PictureMatcher:
        parts: list['DateTimeUtils.MatcherPart']

        def __init__(self):
            self.parts = []

    @staticmethod
    def _canonicalize(text: str) -> str:
        """
        Converts text to the form used to compare it in any case, like jsonata-js: each character in upper case, unless
        that would change its length or make a non-ASCII character ASCII
        """
        if text.isascii():
            return text.upper()
        result = []
        for char in text:
            upper = char.upper()
            result.append(upper if len(upper) == 1 and (char.isascii() or not upper.isascii()) else char)
        return "".join(result)

    class TimestampMatcher:
        """
        Finds the text matching each part of a picture. It finds the same match as a regex made by concatenating the
        parts: each part takes as much as it can, then less until the rest of the timestamp matches. A regex can take a
        very long time to find that a timestamp doesn't match. This records what has failed, so that the time taken is
        proportional to the length of the timestamp times the number of parts.
        """

        # The largest length times number of parts, as in the jsonata-js reference
        _MAX_MATCH_SIZE = 1_000_000

        def __init__(self, parts: Sequence['DateTimeUtils.MatcherPart'], timestamp: str):
            self.parts = parts
            self.timestamp = timestamp
            self.text = DateTimeUtils._canonicalize(timestamp)
            self.length = len(timestamp)
            self._run_ends = {}
            self._occurrences = {}

        def match(self) -> Optional[list[str]]:
            """Returns the text of each part, or None if the timestamp doesn't match"""
            count = len(self.parts)
            # Each part matches at least one character
            if count == 0 or count > self.length or count * (self.length + 1) > self._MAX_MATCH_SIZE:
                return None
            failed = [bytearray(self.length + 1) for _ in self.parts]
            # for each part, the ends that have been tried (see _run) or reached by a number in words
            tried = [{} for _ in self.parts]
            starts = [0]
            cursors = [self._ends(0, 0, tried[0])]
            while cursors:
                index = len(cursors) - 1
                end = next(cursors[index], None)
                if end is None:
                    failed[index][starts.pop()] = 1
                    cursors.pop()
                elif index == count - 1:
                    if end == self.length:
                        return [self.timestamp[i:j] for i, j in zip(starts, starts[1:] + [end])]
                elif not failed[index + 1][end]:
                    starts.append(end)
                    cursors.append(self._ends(index + 1, end, tried[index + 1]))
            return None

        def _ends(self, index: int, pos: int, tried: dict[int, int]) -> Iterator[int]:
            """The positions where a part starting at pos can end, in the order that a regex would try them"""
            part = self.parts[index]
            if part.literal is not None:
                return iter((pos + len(part.literal),) if self._occurs(part.literal, pos) else ())
            if part.words:
                return self._words(pos, tried)
            return self._run(part, pos, tried)

        def _run(self, part: 'DateTimeUtils.MatcherPart', pos: int, tried: dict[int, int]) -> Iterator[int]:
            text = self.text
            ends = self._run_ends.get(part.chars)
            if ends is None:
                ends = self._run_ends[part.chars] = self._find_run_ends(part.chars)
            if part.prefix is not None:
                if part.utc_marker and text.startswith("Z", pos):
                    yield pos + 1
                    return
                if not text.startswith(part.prefix, pos):
                    return
                pos += len(part.prefix)
                if not text.startswith(("-", "+"), pos):
                    return
                pos += 1
                if part.separator is not None:
                    hours_end = ends[pos]
                    if hours_end == pos or not text.startswith(part.separator, hours_end):
                        return
                    pos = hours_end + len(part.separator)
            end = ends[pos]
            if end - pos < part.min_width:
                return
            if part.max_width is not None and end - pos > part.max_width:
                if part.ordinal:
                    return
                end = pos + part.max_width
            if part.ordinal:
                if text.startswith(("TH", "ST", "ND", "RD"), end):
                    yield end + 2
                return
            if part.minutes and text.startswith(":", end) and ends[end + 1] >= end + 3:
                # The minutes are tried before the hours on their own
                yield end + 3
            low = pos + part.min_width
            while True:
                # Skip the ends that have been tried. Going back to this part means that they have failed. Each one
                # links to a position before it, and the links followed are shortened.
                while end in tried:
                    link = tried[end]
                    if link in tried:
                        tried[end] = tried[link]
                    end = link
                if end < low:
                    return
                tried[end] = end - 1
                yield end
                end -= 1

        def _words(self, pos: int, visited: dict[int, int]) -> Iterator[int]:
            # Each position is only continued from once, as the ends found from there have already failed after that
            if pos in visited:
                return
            path = [(pos, iter(self._words_at(pos)))]
            while path:
                start, words = path[-1]
                word = next(words, None)
                if word is None:
                    path.pop()
                    if path:
                        yield start
                else:
                    end = start + len(word)
                    if end not in visited and self.text.startswith(word, start):
                        visited[end] = end
                        path.append((end, iter(self._words_at(end))))

        def _words_at(self, pos: int) -> Sequence[str]:
            return DateTimeUtils._number_words.get(self.text[pos:pos + 1], ())

        def _find_run_ends(self, chars: str) -> list[int]:
            ends = [self.length] * (self.length + 1)
            end = self.length
            for i in range(self.length - 1, -1, -1):
                if self.text[i] not in chars:
                    end = i
                ends[i] = end
            return ends

        def _occurs(self, literal: str, pos: int) -> bool:
            if len(literal) <= 100:
                return self.text.startswith(literal, pos)
            # Comparing a long literal at each position could take time proportional to the square of the length
            found = self._occurrences.get(literal)
            if found is None:
                found = self._occurrences[literal] = self._find_occurrences(literal)
            return pos in found

        def _find_occurrences(self, literal: str) -> set[int]:
            """The positions where the literal occurs, found in a single pass (Knuth-Morris-Pratt)"""
            found = set()
            if len(literal) > self.length:
                return found
            # For each prefix of the literal, the length of its longest proper prefix that is also a suffix of it
            overlap = [0] * len(literal)
            matched = 0
            for i in range(1, len(literal)):
                while matched > 0 and literal[i] != literal[matched]:
                    matched = overlap[matched - 1]
                if literal[i] == literal[matched]:
                    matched += 1
                overlap[i] = matched
            matched = 0
            for i, char in enumerate(self.text):
                while matched > 0 and char != literal[matched]:
                    matched = overlap[matched - 1]
                if char == literal[matched]:
                    matched += 1
                if matched == len(literal):
                    found.add(i + 1 - matched)
                    matched = overlap[matched - 1]
            return found

    # The words that a number can be made of, by their first letter, in the order that they are tried
    _number_words: dict[str, list[str]] = {}


DateTimeUtils._static_initializer()
