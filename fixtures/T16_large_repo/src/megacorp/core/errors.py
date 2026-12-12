class MegaCorpError(Exception):
    pass


class NotFoundError(MegaCorpError):
    pass


class ValidationError(MegaCorpError):
    pass
