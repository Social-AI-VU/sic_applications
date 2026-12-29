# import basic SIC framework components
from sic_framework.core import sic_logging
from sic_framework.core.sic_application import SICApplication
from sic_framework.core.sic_redis import get_redis_settings

# import device(s), service(s), and message(s) we will be using
from sic_framework.services.datastore.redis_datastore import (
    DeleteScopedKeyValuesRequest,
    DeleteScopedRecordRequest,
    GetScopedKeysRequest,
    GetScopedKeyValuesRequest,
    GetScopedRecordRequest,
    RedisDatastore,
    RedisDatastoreConf,
    ScopedKeysMessage,
    ScopedKeyValuesMessage,
    SetScopedKeyValuesRequest,
    SICSuccessMessage,
)


class UserModelDemo(SICApplication):
    """
    Demonstrates user model management with Redis datastore.

    This demo shows how to:
    - Create and store user profiles
    - Update user preferences and interaction history
    - Retrieve specific user data
    - List all keys in a user model
    - Delete specific fields or entire users

    Prerequisites:
    1. Start Redis Datastore: run-redis --data-dir <PATH/TO/STORAGE> --redis-conf <PATH/TO/redis.conf>
    """

    def __init__(self):
        super(UserModelDemo, self).__init__()
        self.datastore = None

        self.set_log_level(sic_logging.INFO)

        # Log files will only be written if set_log_file is called. Must be a valid full path to a directory.
        # self.set_log_file_path("/path/to/log/directory")

        # Load environment variables
        self.load_env("../../conf/.env")

        self.setup()

    def setup(self):
        """Initialize Redis datastore connection."""
        # Use DB_IP, DB_PORT and DB_PASS, for example from conf/.env
        host, port, password = get_redis_settings()
        redis_conf = RedisDatastoreConf(
            host=host,
            port=port,
            password=password,
            namespace="usermodel_demo",
            version="v1",
            developer_id=0,
        )
        self.datastore = RedisDatastore(conf=redis_conf)

    def run(self):
        """Demonstrate comprehensive user model operations."""
        try:
            self.demo_create_users()
            self.demo_retrieve_data()
            self.demo_update_preferences()
            self.demo_inspect_keys()
            self.demo_delete_operations()
            self.demo_interaction_tracking()
        except Exception as e:
            self.logger.error(f"Demo error: {e}")
        finally:
            self.shutdown()

    def demo_create_users(self):
        """Create multiple users with initial profiles."""
        self.logger.info("\n=== Creating User Profiles ===")

        users = {
            "user_001": {
                "name": "Alice",
                "age": "28",
                "language": "en",
                "interaction_count": "0",
                "first_seen": "2026-04-02",
            },
            "user_002": {
                "name": "Bob",
                "age": "35",
                "language": "nl",
                "interaction_count": "0",
                "first_seen": "2026-04-02",
            },
        }

        for user_id, profile in users.items():
            response = self.datastore.request(
                SetScopedKeyValuesRequest(scope_id=user_id, keyvalues=profile)
            )
            if isinstance(response, SICSuccessMessage):
                self.logger.info(f"Created profile for {user_id}")

    def demo_retrieve_data(self):
        """Retrieve specific user data."""
        self.logger.info("\n=== Retrieving User Data ===")

        response = self.datastore.request(
            GetScopedKeyValuesRequest(scope_id="user_001", keys=["name", "language"])
        )

        if isinstance(response, ScopedKeyValuesMessage):
            self.logger.info(f"User {response.scope_id} data: {response.keyvalues}")

    def demo_update_preferences(self):
        """Update user preferences and interaction count."""
        self.logger.info("\n=== Updating User Preferences ===")

        updates = {
            "language": "de",
            "interaction_count": "5",
            "last_interaction": "2026-04-02T10:30:00",
        }

        response = self.datastore.request(
            SetScopedKeyValuesRequest(scope_id="user_001", keyvalues=updates)
        )

        if isinstance(response, SICSuccessMessage):
            self.logger.info("Updated user preferences")

            full_model = self.datastore.request(
                GetScopedRecordRequest(scope_id="user_001")
            )
            self.logger.info(f"Updated profile: {full_model.keyvalues}")

    def demo_inspect_keys(self):
        """List all keys in a user model."""
        self.logger.info("\n=== Inspecting User Model Keys ===")

        response = self.datastore.request(GetScopedKeysRequest(scope_id="user_002"))

        if isinstance(response, ScopedKeysMessage):
            self.logger.info(f"User {response.scope_id} has keys: {response.keys}")

    def demo_delete_operations(self):
        """Demonstrate deleting fields and users."""
        self.logger.info("\n=== Delete Operations ===")

        self.logger.info("Deleting 'age' field from user_002")
        response = self.datastore.request(
            DeleteScopedKeyValuesRequest(scope_id="user_002", keys=["age"])
        )

        if isinstance(response, SICSuccessMessage):
            model = self.datastore.request(GetScopedRecordRequest(scope_id="user_002"))
            self.logger.info(f"User model after deletion: {model.keyvalues}")

        self.logger.info("Deleting entire user_002")
        response = self.datastore.request(
            DeleteScopedRecordRequest(scope_id="user_002")
        )

        if isinstance(response, SICSuccessMessage):
            self.logger.info("User_002 deleted successfully")

    def demo_interaction_tracking(self):
        """Track user interactions over time."""
        self.logger.info("\n=== Tracking User Interactions ===")

        user_id = "user_003"

        for i in range(3):
            interaction_data = {
                "name": "Charlie",
                "last_interaction": f"2026-04-02T10:{30+i}:00",
                "interaction_count": str(i + 1),
                "last_topic": ["greetings", "weather", "goodbye"][i],
            }

            self.datastore.request(
                SetScopedKeyValuesRequest(scope_id=user_id, keyvalues=interaction_data)
            )
            self.logger.info(f"Interaction {i+1} recorded")

        final_model = self.datastore.request(GetScopedRecordRequest(scope_id=user_id))
        self.logger.info(f"Final user model: {final_model.keyvalues}")


if __name__ == "__main__":
    demo = UserModelDemo()
    demo.run()
