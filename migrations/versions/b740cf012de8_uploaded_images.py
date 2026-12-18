"""Slike u PostgreSQL-u i uklanjanje slike pri zameni ili brisanju zapisa."""
from alembic import op
import sqlalchemy as sa

revision = "b740cf012de8"
down_revision = "a1c3e5f7b9d2"
branch_labels = None
depends_on = None

tables = {"users": "profile_image_url", "locations": "image_url",
          "comments": "image_url", "catches": "image_url"}


def upgrade():
    op.create_table("uploaded_images",
        sa.Column("url", sa.String(500), primary_key=True),
        sa.Column("mime_type", sa.String(32), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
    )
    # Svaki upload dobija jedinstven URL. Okidač radi i pri ON DELETE CASCADE.
    op.execute("""
        CREATE FUNCTION drs_remove_old_image() RETURNS trigger AS $$
        DECLARE
            old_url text := to_jsonb(OLD) ->> TG_ARGV[0];
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                IF old_url IS NOT DISTINCT FROM (to_jsonb(NEW) ->> TG_ARGV[0]) THEN
                    RETURN NULL;
                END IF;
            END IF;
            DELETE FROM uploaded_images WHERE url = old_url;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql
    """)
    for table, column in tables.items():
        op.execute(f"""
            CREATE TRIGGER remove_old_image
            AFTER DELETE OR UPDATE OF {column} ON {table}
            FOR EACH ROW EXECUTE FUNCTION drs_remove_old_image('{column}')
        """)


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM uploaded_images)")):
        raise RuntimeError("Tabela sadrži slike. Sačuvajte i prenesite podatke pre downgrade-a.")
    for table in tables:
        op.execute(f"DROP TRIGGER remove_old_image ON {table}")
    op.execute("DROP FUNCTION drs_remove_old_image()")
    op.drop_table("uploaded_images")
