from unittest import skip

from tests.integration.integration_test_case import IntegrationTestCase
from tests.integration.it_utils import (
    MASTER_ACCOUNT,
    fund_wallet_async,
    sign_and_reliable_submission_async,
    test_async_and_sync,
)
from xrpl.models import (
    XRP,
    AccountObjects,
    AccountObjectType,
    XChainBridge,
    XChainCreateBridge,
    XChainModifyBridge,
)
from xrpl.wallet import Wallet


@skip("XChainBridge was removed from xrpld (XRPLF/rippled#8255)")
class TestXChainCreateBridge(IntegrationTestCase):
    @test_async_and_sync(globals())
    async def test_basic_functionality(self, client):
        door_wallet = Wallet.create()
        await fund_wallet_async(door_wallet)
        response = await sign_and_reliable_submission_async(
            XChainCreateBridge(
                account=door_wallet.classic_address,
                xchain_bridge=XChainBridge(
                    locking_chain_door=door_wallet.classic_address,
                    locking_chain_issue=XRP(),
                    issuing_chain_door=MASTER_ACCOUNT,
                    issuing_chain_issue=XRP(),
                ),
                signature_reward="200",
                min_account_create_amount="10000000",
            ),
            door_wallet,
            client,
        )
        self.assertTrue(response.is_successful())
        self.assertEqual(response.result["engine_result"], "tesSUCCESS")

        account_objects1 = await client.request(
            AccountObjects(
                account=door_wallet.classic_address, type=AccountObjectType.BRIDGE
            )
        )
        self.assertEqual(len(account_objects1.result["account_objects"]), 1)
        bridge1 = account_objects1.result["account_objects"][0]
        self.assertEqual(bridge1["SignatureReward"], "200")

        response = await sign_and_reliable_submission_async(
            XChainModifyBridge(
                account=door_wallet.classic_address,
                xchain_bridge=XChainBridge(
                    locking_chain_door=door_wallet.classic_address,
                    locking_chain_issue=XRP(),
                    issuing_chain_door=MASTER_ACCOUNT,
                    issuing_chain_issue=XRP(),
                ),
                signature_reward="300",
                min_account_create_amount="10000000",
            ),
            door_wallet,
        )
        self.assertTrue(response.is_successful())
        self.assertEqual(response.result["engine_result"], "tesSUCCESS")

        account_objects2 = await client.request(
            AccountObjects(
                account=door_wallet.classic_address, type=AccountObjectType.BRIDGE
            )
        )
        self.assertEqual(len(account_objects2.result["account_objects"]), 1)
        bridge2 = account_objects2.result["account_objects"][0]
        self.assertEqual(bridge2["SignatureReward"], "300")
