from abc import ABC, abstractmethod


class BasePaymentGateway(ABC):

    @abstractmethod
    def create_checkout(
        self,
        *,
        payment,
        return_url,
        cancel_url,
    ):
        raise NotImplementedError

    @abstractmethod
    def refund(
        self,
        *,
        payment,
        amount,
    ):
        raise NotImplementedError