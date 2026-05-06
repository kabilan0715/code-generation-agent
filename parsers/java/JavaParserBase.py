from antlr4 import Parser


class JavaParserBase(Parser):
    def DoLastRecordComponent(self):
        return True

    def IsNotIdentifierAssign(self):
        la = self._input.LA(1)
        la2 = self._input.LA(2)
        if la2 != self.ASSIGN:
            return True
        return False

    def CannotBePlusMinus(self):
        return True

    def CannotBeDotLpEq(self):
        return True
